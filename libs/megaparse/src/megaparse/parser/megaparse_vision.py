import asyncio
import base64
import re
from io import BytesIO
from pathlib import Path
from typing import IO, List

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from megaparse_sdk.schema.document import BBOX, Block, Point2D, TextBlock, ImageBlock
from megaparse_sdk.schema.document import Document as MPDocument
from megaparse_sdk.schema.extensions import FileExtension
from pdf2image import convert_from_path

from megaparse.parser import BaseParser
from megaparse.parser.entity import SupportedModel, TagEnum

# BASE_OCR_PROMPT = """
# Transcribe the content of this file into markdown. Be mindful of the formatting.
# Add formatting if you think it is not clear.
# Do not include page breaks and merge content of tables if it is continued in the next page.
# Add tags around what you identify as a table [TABLE], header - complete chain of characters that are repeated at each start of pages - [HEADER], table of content [TOC] in the format '[tag] ... [/tag]'
# Return only the parsed content.
# """

BASE_OCR_PROMPT = """
You are tasked with transcribing and formatting the content of a file into markdown. Your goal is to create a well-structured, readable markdown document that accurately represents the original content while adding appropriate formatting and tags.


Follow these instructions to complete the task:

1. Carefully read through the entire file content.

2. Transcribe the content into markdown format, paying close attention to the existing formatting and structure.

3. If you encounter any unclear formatting in the original content, use your judgment to add appropriate markdown formatting to improve readability and structure.

4. For tables, headers, table of contents, and images, add the following tags:
   - Tables: Enclose the entire table in [TABLE] and [/TABLE] tags. Merge content of tables if it is continued in the next page.
   - Headers (complete chain of characters repeated at the start of each page): Enclose in [HEADER] and [/HEADER] tags inside the markdown file.
   - Table of contents: Enclose in [TOC] and [/TOC] tags
   - Images/Screenshots: When you encounter an embedded image or screenshot in the document, mark it with [IMAGE page=N]placeholder[/IMAGE] where N is the page number (0-indexed). Do not attempt to describe the image content, just mark its location. Continue transcribing text around images normally.

5. When transcribing tables:
   - If a table continues across multiple pages, merge the content into a single, cohesive table.
   - Use proper markdown table formatting with pipes (|) and hyphens (-) for table structure.

6. Do not include page breaks in your transcription.

7. Maintain the logical flow and structure of the document, ensuring that sections and subsections are properly formatted using markdown headers (# for main headers, ## for subheaders, etc.).

8. Use appropriate markdown syntax for other formatting elements such as bold, italic, lists, and code blocks as needed.

9. Return only the parsed content in markdown format, including the specified tags for tables, headers, table of contents, and images.
"""

IMAGE_DESCRIPTION_PROMPT = """
You are analyzing a screenshot from technical product documentation.

Provide a structured analysis:
1. **Title**: Window/dialog title or main heading visible in the screenshot
2. **Function**: Primary purpose or functionality shown in the screenshot
3. **Highlights**: Any highlighted, selected, or emphasized UI elements (buttons, fields, menus, etc.)
4. **Description**: Detailed description (3-5 sentences) covering:
   - What the screenshot shows
   - Key UI elements and their arrangement
   - Any visible data, settings, or configuration options
   - User actions or workflow demonstrated
   - Context within the broader application

If this appears to be a software GUI, focus on UI elements, buttons, menus, and workflow.
If not a GUI (e.g., diagram, chart), provide a general description of what's shown.

Return ONLY a JSON object with keys: title, function, highlights, description
Do not include any other text or formatting outside the JSON object.
"""


class MegaParseVision(BaseParser):
    supported_extensions = [FileExtension.PDF]

    def __init__(self, model: BaseChatModel, **kwargs):
        if hasattr(model, "model_name"):
            if not SupportedModel.is_supported(model.model_name):
                raise ValueError(
                    f"Invald model name, MegaParse vision only supports model that have vision capabilities. "
                    f"{model.model_name} is not supported."
                )
        self.model = model

        self.parsed_chunks: list[str] | None = None

    def process_file(self, file_path: str, image_format: str = "PNG") -> List[str]:
        """
        Process a PDF file and convert its pages to base64 encoded images.

        :param file_path: Path to the PDF file
        :param image_format: Format to save the images (default: PNG)
        :return: List of base64 encoded images
        """
        try:
            images = convert_from_path(file_path)
            images_base64 = []
            for image in images:
                buffered = BytesIO()
                image.save(buffered, format=image_format)
                image_base64 = base64.b64encode(buffered.getvalue()).decode("utf-8")
                images_base64.append(image_base64)
            return images_base64
        except Exception as e:
            raise ValueError(f"Error processing PDF file: {str(e)}")

    def get_element(self, tag: TagEnum, chunk: str):
        pattern = rf"\[{tag.value}\]([\s\S]*?)\[/{tag.value}\]"
        all_elmts = re.findall(pattern, chunk)
        if not all_elmts:
            print(f"No {tag.value} found in the chunk")
            return []
        return [elmt.strip() for elmt in all_elmts]

    async def asend_to_mlm(self, images_data: List[str]) -> str:
        """
        Send images to the language model for processing.

        :param images_data: List of base64 encoded images
        :return: Processed content as a string
        """
        images_prompt = [
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{image_data}"},
            }
            for image_data in images_data
        ]
        message = HumanMessage(
            content=[
                {"type": "text", "text": BASE_OCR_PROMPT},
                *images_prompt,
            ],
        )
        response = await self.model.ainvoke([message])
        return str(response.content)

    def send_to_mlm(self, images_data: List[str]) -> str:
        """
        Send images to the language model for processing.

        :param images_data: List of base64 encoded images
        :return: Processed content as a string
        """
        images_prompt = [
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{image_data}"},
            }
            for image_data in images_data
        ]
        message = HumanMessage(
            content=[
                {"type": "text", "text": BASE_OCR_PROMPT},
                *images_prompt,
            ],
        )
        response = self.model.invoke([message])
        return str(response.content)

    def describe_image(self, image_base64: str, page_num: int) -> dict:
        """
        Generate structured description for a screenshot/image.

        :param image_base64: Base64 encoded image
        :param page_num: Page number where image appears
        :return: Dict with title, function, highlights, description
        """
        import json

        message = HumanMessage(
            content=[
                {"type": "text", "text": IMAGE_DESCRIPTION_PROMPT},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"},
                },
            ]
        )
        response = self.model.invoke([message])

        # Parse JSON response
        response_text = str(response.content)

        # Try direct JSON parsing
        try:
            return json.loads(response_text)
        except json.JSONDecodeError:
            pass

        # Try extracting JSON from markdown code blocks
        json_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', response_text, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass

        # Fallback
        return {
            "title": "Unknown",
            "function": "Unable to analyze",
            "highlights": "None",
            "description": response_text,
        }

    def _format_image_description(self, desc: dict) -> str:
        """Format image description with structure and disclaimer."""
        parts = ["**Screenshot Description** *(AI-generated)*\n"]

        if desc.get("title") and desc["title"] != "Unknown":
            parts.append(f"**Title:** {desc['title']}")

        if desc.get("function"):
            parts.append(f"**Function:** {desc['function']}")

        if desc.get("highlights") and desc["highlights"] != "None":
            parts.append(f"**Highlights:** {desc['highlights']}")

        if desc.get("description"):
            parts.append(f"\n{desc['description']}")

        return "\n".join(parts)

    async def aconvert(
        self,
        file_path: str | Path | None = None,
        file: IO[bytes] | None = None,
        file_extension: FileExtension | None = None,
        batch_size: int = 3,
        **kwargs,
    ) -> MPDocument:
        """
        Parse a PDF file and process its content using the language model.

        :param file_path: Path to the PDF file
        :param batch_size: Number of pages to process concurrently
        :return: List of processed content strings
        """
        if not file_path:
            raise ValueError("File_path should be provided to run MegaParseVision")

        if isinstance(file_path, Path):
            file_path = str(file_path)

        self.check_supported_extension(file_extension, file_path)

        pdf_base64 = self.process_file(file_path)
        self.pdf_base64 = pdf_base64  # Store for use in __to_elements_list__
        n_pages = len(pdf_base64)
        tasks = [
            self.asend_to_mlm(pdf_base64[i : i + batch_size])
            for i in range(0, len(pdf_base64), batch_size)
        ]
        self.parsed_chunks = await asyncio.gather(*tasks)
        cleaned_content, image_metadata = self.get_cleaned_content("\n".join(self.parsed_chunks))
        return self.__to_elements_list__(cleaned_content, image_metadata, n_pages)

    def convert(
        self,
        file_path: str | Path | None = None,
        file: IO[bytes] | None = None,
        file_extension: FileExtension | None = None,
        batch_size: int = 3,
        **kwargs,
    ) -> MPDocument:
        """
        Parse a PDF file and process its content using the language model.

        :param file_path: Path to the PDF file
        :param batch_size: Number of pages to process at a time
        :return: List of processed content strings
        """
        if not file_path:
            raise ValueError("File_path should be provided to run MegaParseVision")

        if isinstance(file_path, Path):
            file_path = str(file_path)

        self.check_supported_extension(file_extension, file_path)

        pdf_base64 = self.process_file(file_path)
        self.pdf_base64 = pdf_base64  # Store for use in __to_elements_list__
        n_pages = len(pdf_base64)
        chunks = [
            pdf_base64[i : i + batch_size]
            for i in range(0, len(pdf_base64), batch_size)
        ]
        self.parsed_chunks = []
        for chunk in chunks:
            response = self.send_to_mlm(chunk)
            self.parsed_chunks.append(response)
        cleaned_content, image_metadata = self.get_cleaned_content("\n".join(self.parsed_chunks))
        return self.__to_elements_list__(cleaned_content, image_metadata, n_pages)

    def get_cleaned_content(self, parsed_file: str) -> tuple[str, list[dict]]:
        """
        Get cleaned parsed file without any tags defined in TagEnum.

        This method removes all tags from TagEnum from the parsed file, formats the content,
        and handles the HEADER tag specially by keeping only the first occurrence.

        Args:
            parsed_file (str): The parsed file content with tags.

        Returns:
            tuple[str, list[dict]]: The cleaned content without TagEnum tags and list of image metadata.

        """
        # Extract IMAGE tags with page numbers before cleaning
        image_pattern = r"\[IMAGE page=(\d+)\](.*?)\[/IMAGE\]"
        images = []
        for match in re.finditer(image_pattern, parsed_file, re.DOTALL):
            images.append(
                {
                    "page": int(match.group(1)),
                    "placeholder": match.group(2).strip(),
                    "marker": f"{{IMAGE_{len(images)}}}",  # Unique marker
                }
            )

        # Replace IMAGE tags with markers
        for i, img in enumerate(images):
            parsed_file = re.sub(
                rf"\[IMAGE page={img['page']}\].*?\[/IMAGE\]",
                img["marker"],
                parsed_file,
                count=1,
                flags=re.DOTALL,
            )

        tag_pattern = "|".join(map(re.escape, TagEnum.__members__.values()))
        tag_regex = rf"\[({tag_pattern})\](.*?)\[/\1\]"
        # handle the HEADER tag specially
        header_pattern = rf"\[{TagEnum.HEADER.value}\](.*?)\[/{TagEnum.HEADER.value}\]"
        headers = re.findall(header_pattern, parsed_file, re.DOTALL)
        if headers:
            first_header = headers[0].strip()
            # Remove all HEADER tags and their content
            parsed_file = re.sub(header_pattern, "", parsed_file, flags=re.DOTALL)
            # Add the first header back at the beginning
            parsed_file = f"{first_header}\n{parsed_file}"

        # Remove all other tags
        def remove_tag(match):
            return match.group(2)

        cleaned_content = re.sub(tag_regex, remove_tag, parsed_file, flags=re.DOTALL)

        cleaned_content = re.sub(r"^```.*$\n?", "", cleaned_content, flags=re.MULTILINE)
        cleaned_content = re.sub(r"\n\s*\n", "\n\n", cleaned_content)
        cleaned_content = cleaned_content.replace("|\n\n|", "|\n|")
        cleaned_content = cleaned_content.strip()

        return cleaned_content, images

    def __to_elements_list__(
        self, cleaned_content: str, image_metadata: list[dict], n_pages: int
    ) -> MPDocument:
        """
        Convert cleaned content and image metadata into a Document with mixed TextBlock and ImageBlock objects.

        :param cleaned_content: Cleaned markdown content with image markers
        :param image_metadata: List of image metadata dicts with page, marker, description
        :param n_pages: Total number of pages in document
        :return: MPDocument with interleaved text and image blocks
        """
        # If no images, return single text block (original behavior)
        if not image_metadata:
            list_blocks: List[Block] = [
                TextBlock(
                    text=cleaned_content,
                    metadata={},
                    page_range=(0, n_pages - 1),
                    bbox=BBOX(
                        top_left=Point2D(x=0, y=0), bottom_right=Point2D(x=1, y=1)
                    ),
                )
            ]
            return MPDocument(
                metadata={},
                detection_origin="megaparse_vision",
                content=list_blocks,
            )

        # Generate descriptions for each image
        for img_meta in image_metadata:
            page_idx = img_meta["page"]
            page_image = self.pdf_base64[page_idx]

            description_dict = self.describe_image(page_image, page_idx)
            img_meta["description"] = self._format_image_description(description_dict)

        # Split content by image markers and create blocks
        blocks: List[Block] = []
        parts = cleaned_content.split("{IMAGE_")

        # First text block (before any images)
        if parts[0].strip():
            blocks.append(
                TextBlock(
                    text=parts[0].strip(),
                    metadata={},
                    page_range=(0, n_pages - 1),
                    bbox=BBOX(
                        top_left=Point2D(x=0, y=0), bottom_right=Point2D(x=1, y=1)
                    ),
                )
            )

        # Interleave text and image blocks
        for i, part in enumerate(parts[1:]):
            # Add image block
            img_meta = image_metadata[i]
            blocks.append(
                ImageBlock(
                    text=img_meta["description"],
                    caption=f"Screenshot from page {img_meta['page'] + 1}",
                    metadata={"page": img_meta["page"], "ai_generated": True},
                    page_range=(img_meta["page"], img_meta["page"]),
                    bbox=BBOX(
                        top_left=Point2D(x=0, y=0), bottom_right=Point2D(x=1, y=1)
                    ),
                )
            )

            # Add following text (after the marker)
            text_content = part.split("}", 1)[1] if "}" in part else ""
            if text_content.strip():
                blocks.append(
                    TextBlock(
                        text=text_content.strip(),
                        metadata={},
                        page_range=(0, n_pages - 1),
                        bbox=BBOX(
                            top_left=Point2D(x=0, y=0),
                            bottom_right=Point2D(x=1, y=1),
                        ),
                    )
                )

        return MPDocument(
            metadata={"language": "en", "enhanced_vision": True},
            detection_origin="megaparse_vision_enhanced",
            content=blocks,
        )
