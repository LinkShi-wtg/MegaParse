import io
import os
import tempfile
from typing import Any, Optional

import httpx
import psutil
import uvicorn
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from langchain_anthropic import ChatAnthropic
from langchain_community.document_loaders import PlaywrightURLLoader
from langchain_openai import AzureChatOpenAI, ChatOpenAI
from llama_parse.utils import Language
from megaparse_sdk.schema.document import Document
from megaparse_sdk.schema.extensions import FileExtension
from megaparse_sdk.schema.parser_config import (
    ParseFileConfig,
    ParserType,
    StrategyEnum,
)
from megaparse_sdk.schema.supported_models import SupportedModel

from megaparse import MegaParse
from megaparse.api.exceptions.megaparse_exceptions import (
    HTTPDownloadError,
    HTTPFileNotFound,
    HTTPModelNotSupported,
    HTTPParsingException,
    ParsingException,
)
from megaparse.parser.builder import ParserBuilder, parser_dict

app = FastAPI()

playwright_loader = PlaywrightURLLoader(urls=[], remove_selectors=["header", "footer"])


def serialize_block(block) -> dict:
    """
    Serialize a Block object to a dictionary, preserving all fields.

    Handles all block types: TextBlock, TitleBlock, SubTitleBlock, ImageBlock,
    TableBlock, ListBlock, HeaderBlock, FooterBlock, etc.
    """
    block_dict = {
        "block_id": str(block.block_id) if hasattr(block, 'block_id') and block.block_id else None,
        "metadata": block.metadata if hasattr(block, 'metadata') else {},
        "bbox": [[block.bbox.top_left.x, block.bbox.top_left.y],
                [block.bbox.bottom_right.x, block.bbox.bottom_right.y]] if hasattr(block, 'bbox') and block.bbox else None,
        "page_range": list(block.page_range) if hasattr(block, 'page_range') and block.page_range else None,
    }

    # Add text field for TextBlock and subclasses
    if hasattr(block, 'text'):
        block_dict['text'] = str(block.text) if block.text is not None else ""

    # Add depth field for SubTitleBlock, ListElementBlock
    if hasattr(block, 'depth'):
        block_dict['depth'] = block.depth

    # Add caption field for ImageBlock, TableBlock
    if hasattr(block, 'caption'):
        block_dict['caption'] = block.caption

    # Add list_elements for ListBlock
    if hasattr(block, 'list_elements'):
        block_dict['list_elements'] = [serialize_block(elem) for elem in block.list_elements]

    return block_dict


def serialize_document(doc) -> dict:
    """
    Serialize a Document object to a dictionary, preserving all fields including text.

    Note: FastAPI's automatic serialization strips certain fields when using Pydantic models,
    so we manually serialize to ensure all data is preserved.
    """
    return {
        "file_name": doc.file_name if hasattr(doc, 'file_name') else None,
        "table_of_contents": doc.table_of_contents if hasattr(doc, 'table_of_contents') else None,
        "content": [serialize_block(block) for block in doc.content] if hasattr(doc, 'content') else [],
        "detection_origin": doc.detection_origin if hasattr(doc, 'detection_origin') else None,
        "metadata": doc.metadata if hasattr(doc, 'metadata') else {}
    }


def parser_builder_dep():
    return ParserBuilder()


def get_playwright_loader():
    return playwright_loader


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


def _check_free_memory() -> bool:
    """Reject traffic when free memory is below minimum (default 2GB)."""
    mem = psutil.virtual_memory()
    memory_free_minimum = int(os.environ.get("MEMORY_FREE_MINIMUM_MB", 2048))

    if mem.available <= memory_free_minimum * 1024 * 1024:
        return False
    return True


@app.post(
    "/v1/file",
)
async def parse_file(
    file: UploadFile = File(...),
    method: ParserType = Form(ParserType.UNSTRUCTURED),
    strategy: StrategyEnum = Form(StrategyEnum.AUTO),
    check_table: bool = Form(False),
    language: Language = Form(Language.ENGLISH),
    parsing_instruction: Optional[str] = Form(None),
    model_name: Optional[SupportedModel] = Form(SupportedModel.GPT_4O),
    parser_builder=Depends(parser_builder_dep),
):
    if not _check_free_memory():
        raise HTTPException(
            status_code=503, detail="Service unavailable due to low memory"
        )
    model = None
    # Create model if needed for table checking or vision parsing
    if model_name and (check_table or method == ParserType.MEGAPARSE_VISION):
        if model_name.startswith("gpt"):
            # Check if Azure configuration is provided
            azure_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
            if azure_endpoint:
                model = AzureChatOpenAI(
                    azure_endpoint=azure_endpoint,
                    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
                    api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview"),
                    deployment_name=os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME"),
                    model_name=model_name,
                )  # type: ignore
            else:
                # Fallback to standard OpenAI
                model = ChatOpenAI(model=model_name, api_key=os.getenv("OPENAI_API_KEY"))  # type: ignore
        elif model_name.startswith("claude"):
            model = ChatAnthropic(
                model_name=model_name,
                api_key=os.getenv("ANTHROPIC_API_KEY"),  # type: ignore
                timeout=60,
                stop=None,
            )

        else:
            raise HTTPModelNotSupported()

    parser_config = ParseFileConfig(
        method=method,
        strategy=strategy,
        llm_model_name=model_name if model_name and check_table else SupportedModel.GPT_4,
        check_table=check_table,
        language=language,
        parsing_instruction=parsing_instruction,
    )
    try:
        # Build parser with config
        parser_class = parser_dict.get(method)
        if not parser_class:
            raise ValueError(f"Unsupported parser method: {method}")

        # Build parser kwargs from config
        parser_kwargs = parser_config.model_dump()
        # Add model to kwargs if it was created
        if model:
            parser_kwargs['model'] = model

        parser = parser_class(**parser_kwargs)

        if not file.filename:
            raise HTTPFileNotFound("No filename provided")
        _, extension_str = os.path.splitext(file.filename)
        try:
            extension = FileExtension(extension_str)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Unsupported file extension: {extension_str}")
        file_bytes = await file.read()

        # MegaParseVision requires a file path, so save to temp file
        if method == ParserType.MEGAPARSE_VISION:
            with tempfile.NamedTemporaryFile(delete=False, suffix=extension) as temp_file:
                temp_file.write(file_bytes)
                temp_file_path = temp_file.name
            try:
                result = await parser.aconvert(file_path=temp_file_path, file_extension=extension)
                return {"message": "File parsed successfully", "result": serialize_document(result)}
            finally:
                # Clean up temp file
                if os.path.exists(temp_file_path):
                    os.unlink(temp_file_path)
        else:
            # Other parsers can use file stream
            file_stream = io.BytesIO(file_bytes)
            result = await parser.aconvert(file=file_stream, file_extension=extension)
            return {"message": "File parsed successfully", "result": serialize_document(result)}
    except ParsingException as e:
        print(e)
        raise HTTPParsingException(file.filename)
    except ValueError as e:
        print(e)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        print(e)
        raise HTTPException(status_code=500, detail=str(e))


@app.post(
    "/v1/url",
)
async def upload_url(
    url: str, playwright_loader=Depends(get_playwright_loader)
) -> dict[str, Any]:
    playwright_loader.urls = [url]

    if url.endswith(".pdf"):
        ## Download the file

        async with httpx.AsyncClient() as client:
            response = await client.get(url)
        if response.status_code != 200:
            raise HTTPDownloadError(url)

        with tempfile.NamedTemporaryFile(delete=False, suffix="pdf") as temp_file:
            temp_file.write(response.content)
            try:
                megaparse = MegaParse()
                result = await megaparse.aload(temp_file.name)
                return {"message": "File parsed successfully", "result": result}
            except ParsingException:
                raise HTTPParsingException(url)
    else:
        data = await playwright_loader.aload()
        # Now turn the data into a string
        extracted_content = ""
        for page in data:
            extracted_content += page.page_content
        if not extracted_content:
            raise HTTPDownloadError(
                url,
                message="Failed to extract content from the website. Valid URL example : https://www.quivr.com",
            )
        return {
            "message": "Website content parsed successfully",
            "result": extracted_content,
        }


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
