# MegaParse API Usage Guide

MegaParse provides an HTTP API for turning documents into structured content. Its highest-accuracy path, `megaparse_vision`, uses a vision-oriented pipeline that preprocesses PDFs, converts pages into images, and relies on Azure OpenAI to understand text, layout, tables, and other structural elements before assembling the final result as Markdown and JSON-friendly output.

```mermaid
graph LR
    subgraph Azure["LLM Processing"]
        OCR[Text]
        Layout[Layout]
        Table[Table]
        Image[Image]
    end

    subgraph Pipeline["Processing Pipeline"]
        PDF[PDF]
        Preprocess[Preprocessing]
        ImageConv[Convertion]
        VisionAPI[LLM API]
        Extract[Extraction]
        Output[JSON Output]

        PDF --> Preprocess
        Preprocess --> ImageConv
        ImageConv -->|Page Images|VisionAPI
        ImageConv -->|Prompts|VisionAPI
        Extract --> Output
    end

    VisionAPI -.-> |Vision Analysis|Azure
    Azure -.-> Extract
```

## Quick Start

**Base URL**: `http://localhost:8000`

### Basic Usage
```bash
curl -X POST http://localhost:8000/v1/file -F "file=@document.pdf"
```

### Maximum Accuracy
```bash
curl -X POST http://localhost:8000/v1/file \
  -F "file=@document.pdf" \
  -F "method=megaparse_vision" \
  -F "model_name=gpt-4o"
```

---

## API Endpoint

**POST /v1/file** - Parse a document file

**Content-Type**: `multipart/form-data`

---

## Parameters Reference

| Parameter | Type | Default | Options | Description |
|-----------|------|---------|---------|-------------|
| `file` | File | *required* | - | Document file to parse |
| `method` | String | `unstructured` | `unstructured`, `megaparse_vision`, `llama_parser` | Parsing method |
| `strategy` | String | `auto` | `auto`, `fast`, `hi_res` | OCR strategy (unstructured only) |
| `check_table` | Boolean | `false` | `true`, `false` | Use LLM for table validation |
| `model_name` | String | `gpt-4o` | See [Supported Models](#supported-models) | LLM model name |
| `language` | String | `en` | `en`, `es`, `fr`, `de`, `ch_sim`, `ch_tra`, `ja`, `ko`, etc. | Document language (see [Language Codes](#language-codes)) |
| `parsing_instruction` | String | `null` | Any text | Custom parsing instructions |

---

## Parsing Methods

### 1. `unstructured` (Default - Fast)
- General purpose, works with all file types
- Supports: PDF, DOCX, XLSX, PPTX, CSV, TXT, HTML, MD
- Speed: ⚡⚡⚡⚡⚡ | Accuracy: ⭐⭐⭐

### 2. `megaparse_vision` (Best Accuracy)
- Uses Azure GPT-4o Vision to understand document layout
- Supports: PDF only
- Speed: ⚡⚡ | Accuracy: ⭐⭐⭐⭐⭐
- **Requires**: Azure OpenAI credentials

### 3. `llama_parser`
- Alternative LlamaIndex-based parsing
- Supports: PDF only
- **Requires**: `LLAMA_CLOUD_API_KEY`

---

## Best Accuracy Configurations

### ✅ Maximum Accuracy: Vision Method (PDF Only)

**Simple - Highest Quality:**
```bash
curl -X POST http://localhost:8000/v1/file \
  -F "file=@document.pdf" \
  -F "method=megaparse_vision" \
  -F "model_name=gpt-4o"
```

**Why this is best:**
- GPT-4o Vision sees the **full visual layout** (tables, images, formatting)
- No additional parameters needed - vision already handles everything
- ⚠️ **Do NOT combine** with `check_table=true` or `strategy=hi_res` (redundant/ignored)

**With Custom Instructions:**
```bash
curl -X POST http://localhost:8000/v1/file \
  -F "file=@document.pdf" \
  -F "method=megaparse_vision" \
  -F "model_name=gpt-4o" \
  -F "parsing_instruction=Focus on tables, ignore headers/footers"
```

---

### ⚖️ Balanced Accuracy: Unstructured + Table Enhancement

**For faster processing with AI table validation:**
```bash
curl -X POST http://localhost:8000/v1/file \
  -F "file=@document.pdf" \
  -F "method=unstructured" \
  -F "strategy=hi_res" \
  -F "check_table=true" \
  -F "model_name=gpt-4o"
```

**Parameter Combination:**
- `strategy=hi_res` - High-quality OCR for scanned docs
- `check_table=true` - AI validates table structure
- This combination works ONLY with `method=unstructured`

---

### 🌍 Non-English Documents

**For `unstructured` method (language parameter is used):**

```bash
curl -X POST http://localhost:8000/v1/file \
  -F "file=@document.pdf" \
  -F "method=unstructured" \
  -F "strategy=hi_res" \
  -F "language=ch_sim"
```

---

## Parameter Compatibility Matrix

| Parameter | `unstructured` | `megaparse_vision` | `llama_parser` |
|-----------|----------------|-------------------|----------------|
| `strategy` | ✅ Used | ❌ Ignored | ❌ Ignored |
| `check_table` | ✅ Used | ⚠️ Redundant | ⚠️ Redundant |
| `model_name` | ✅ (if check_table) | ✅ Required | ❌ N/A |
| `language` | ✅ Used | ❌ Ignored* | ✅ Used |
| `parsing_instruction` | ❌ N/A | ❌ Ignored | ✅ Used |

**Key Points:**
- **`megaparse_vision`** converts pages to images and sends to GPT-4o - it doesn't use OCR strategies
- **`check_table=true`** is redundant with vision (vision already sees tables)
- **`strategy`** only affects `unstructured` method
- **`language`** and **`parsing_instruction`** are ignored by `megaparse_vision` (GPT-4o Vision is inherently multilingual and uses a hardcoded prompt)

---

## Common Use Cases

### Text-Based PDF (Digital)
```bash
curl -X POST http://localhost:8000/v1/file \
  -F "file=@document.pdf" \
  -F "strategy=fast"
```
Speed: ⚡⚡⚡⚡⚡ | Accuracy: ⭐⭐⭐

---

### Scanned Document / Image PDF
```bash
curl -X POST http://localhost:8000/v1/file \
  -F "file=@scanned.pdf" \
  -F "method=megaparse_vision" \
  -F "model_name=gpt-4o"
```
Speed: ⚡⚡ | Accuracy: ⭐⭐⭐⭐⭐

---

### Complex Tables & Layout
```bash
curl -X POST http://localhost:8000/v1/file \
  -F "file=@report.pdf" \
  -F "method=megaparse_vision" \
  -F "model_name=gpt-4o"
```
Speed: ⚡⚡ | Accuracy: ⭐⭐⭐⭐⭐

---

### Office Documents (Word/Excel)
```bash
curl -X POST http://localhost:8000/v1/file -F "file=@document.docx"
curl -X POST http://localhost:8000/v1/file -F "file=@spreadsheet.xlsx"
```

---

## Response Format

```json
{
  "message": "File parsed successfully",
  "result": {
    "file_name": "document.pdf",
    "table_of_contents": null,
    "content": [{
      "block_id": "uuid-here",
      "text": "Extracted text content...",
      "metadata": {},
      "bbox": [[0.0, 0.0], [1.0, 1.0]],
      "page_range": [0, 3]
    }],
    "detection_origin": "megaparse_vision",
    "metadata": {
      "Title": "Document Title",
      "Author": "Author Name"
    }
  }
}
```

### Key Fields
- **`content[].text`** - Extracted text (markdown format)
- **`content[].bbox`** - Bounding box `[[x0,y0], [x1,y1]]`
- **`content[].page_range`** - Pages `[start, end]`
- **`detection_origin`** - Method used

---

## URL Parsing Endpoint

**POST /v1/url** - Parse content from a URL

**Content-Type**: `application/x-www-form-urlencoded` or query parameter

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `url` | String | Yes | URL to parse (PDF file or webpage) |

### Behavior

The endpoint handles two types of URLs differently:

1. **PDF URLs** (ending in `.pdf`): Downloads and parses the PDF file using MegaParse
2. **Web Pages**: Uses Playwright to scrape and extract text content

### Examples

#### Parse a PDF from URL
```bash
curl -X POST "http://localhost:8000/v1/url?url=https://example.com/document.pdf"
```

#### Scrape a Webpage
```bash
curl -X POST "http://localhost:8000/v1/url?url=https://www.example.com"
```

### Response Format

**For PDF URLs:**
```json
{
  "message": "File parsed successfully",
  "result": {
    "file_name": null,
    "content": [...],
    "detection_origin": "unstructured",
    "metadata": {}
  }
}
```

**For Web Pages:**
```json
{
  "message": "Website content parsed successfully",
  "result": "Extracted text content from the webpage..."
}
```

### Error Codes

| Code | Message | Cause |
|------|---------|-------|
| 400 | Download error | Failed to download PDF from URL |
| 400 | Failed to extract content | Playwright couldn't extract webpage content |

---

## PowerShell Examples

### Extract and Save Text
```powershell
$response = curl.exe -X POST http://localhost:8000/v1/file `
  -F "file=@document.pdf" `
  -F "method=megaparse_vision" `
  -F "model_name=gpt-4o" | ConvertFrom-Json

# Save to markdown file
$response.result.content[0].text | Out-File -FilePath "output.md" -Encoding UTF8
```

---

## Python Examples

```python
import requests

# High-accuracy parsing
with open('document.pdf', 'rb') as f:
    response = requests.post(
        'http://localhost:8000/v1/file',
        files={'file': f},
        data={
            'method': 'megaparse_vision',
            'model_name': 'gpt-4o'
        }
    )

result = response.json()
text = result['result']['content'][0]['text']

# Save to file
with open('output.md', 'w', encoding='utf-8') as out:
    out.write(text)
```

---

## GPT-4o Vision Prompt

When using `method=megaparse_vision`, this prompt is sent to GPT-4o:

```
You are tasked with transcribing and formatting the content of a file into markdown.

Instructions:
1. Transcribe content into markdown format
2. For tables: Enclose in [TABLE][/TABLE] tags, merge across pages
3. For headers: Enclose repeated page headers in [HEADER][/HEADER] tags
4. For TOC: Enclose in [TOC][/TOC] tags
5. Use proper markdown syntax (# headers, |tables|, **bold**, etc.)
6. Do not include page breaks
7. Maintain logical document structure
8. Return only the parsed markdown content
```

**Page Batching:** Images are sent in batches of 3 pages per request.

---

## Accuracy Comparison

| Configuration | Speed | Accuracy | Cost | When to Use |
|--------------|-------|----------|------|-------------|
| `unstructured` + `fast` | ⚡⚡⚡⚡⚡ | ⭐⭐⭐ | 💰 | Digital PDFs |
| `unstructured` + `auto` | ⚡⚡⚡⚡ | ⭐⭐⭐⭐ | 💰 | General purpose |
| `unstructured` + `hi_res` | ⚡⚡⚡ | ⭐⭐⭐⭐ | 💰💰 | Scanned docs |
| `unstructured` + `hi_res` + `check_table=true` | ⚡⚡⚡ | ⭐⭐⭐⭐ | 💰💰 | Documents with tables |
| **`megaparse_vision`** | ⚡⚡ | **⭐⭐⭐⭐⭐** | 💰💰💰 | **Maximum accuracy** |

---

## Environment Setup

### Azure OpenAI Configuration

Required when using GPT models with Azure:

```env
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your-api-key
AZURE_OPENAI_API_VERSION=2024-02-15-preview
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4o
```

### Standard OpenAI Configuration

Used when Azure environment variables are not set:

```env
OPENAI_API_KEY=your-openai-api-key
```

### Anthropic Configuration

Required when using Claude models:

```env
ANTHROPIC_API_KEY=your-anthropic-api-key
```

### LlamaIndex Configuration

Required for `llama_parser` method:

```env
LLAMA_CLOUD_API_KEY=your-llama-cloud-api-key
```

### Server Configuration

Optional server tuning:

```env
# Minimum free memory (in MB) before returning 503 errors (default: 2048)
MEMORY_FREE_MINIMUM_MB=2048
```

### Provider Selection Logic

The API automatically selects the provider based on model name and available credentials:

| Model Pattern | Provider Priority |
|---------------|-------------------|
| `gpt-*` | Azure OpenAI (if `AZURE_OPENAI_ENDPOINT` set) → Standard OpenAI |
| `claude-*` | Anthropic |

---

## Supported Models

### OpenAI Models

| Model | Value | Best For |
|-------|-------|----------|
| GPT-4o | `gpt-4o` | **Recommended** - Best vision + speed balance |
| GPT-4o Mini | `gpt-4o-mini` | Cost-effective option |
| GPT-4 Turbo | `gpt-4-turbo` | High capability |
| GPT-4 | `gpt-4` | Original GPT-4 |
| GPT-3.5 Turbo | `gpt-3.5-turbo` | Fastest, lowest cost |

### Anthropic Models

| Model | Value | Best For |
|-------|-------|----------|
| Claude 3.5 Sonnet (Latest) | `claude-3-5-sonnet-latest` | **Recommended** - Best Claude model |
| Claude 3.5 Sonnet | `claude-3-5-sonnet-20241022` | Stable version |
| Claude 3.5 Haiku (Latest) | `claude-3-5-haiku-latest` | Fast + capable |
| Claude 3.5 Haiku | `claude-3-5-haiku-20241022` | Stable version |
| Claude 3 Opus (Latest) | `claude-3-opus-latest` | Maximum capability |
| Claude 3 Opus | `claude-3-opus-20240229` | Stable version |
| Claude 3 Sonnet | `claude-3-sonnet-20240229` | Balanced |
| Claude 3 Haiku | `claude-3-haiku-20240307` | Fastest Claude |

---

## Language Codes

The `language` parameter accepts ISO language codes. Common values:

| Language | Code | Language | Code |
|----------|------|----------|------|
| English | `en` | Japanese | `ja` |
| Spanish | `es` | Korean | `ko` |
| French | `fr` | Arabic | `ar` |
| German | `de` | Hindi | `hi` |
| Italian | `it` | Russian | `ru` |
| Portuguese | `pt` | Thai | `th` |
| Dutch | `nl` | Vietnamese | `vi` |
| Polish | `pl` | Turkish | `tr` |
| **Simplified Chinese** | `ch_sim` | **Traditional Chinese** | `ch_tra` |

**Note**: Chinese uses `ch_sim` (Simplified) or `ch_tra` (Traditional), not `zh`.

For the complete list of 80+ supported languages, see the [Language enum](../libs/megaparse_sdk/megaparse_sdk/schema/languages.py).

---

## Supported Formats

| Format | Extensions | Supported Methods |
|--------|-----------|-------------------|
| PDF | `.pdf` | All methods |
| Word | `.docx` | `unstructured` only |
| Excel | `.xlsx`, `.xls` | `unstructured` only |
| PowerPoint | `.pptx` | `unstructured` only |
| CSV | `.csv` | `unstructured` only |
| Text | `.txt` | `unstructured` only |
| HTML | `.html` | `unstructured` only |
| Markdown | `.md` | `unstructured` only |

---

## Quick Reference

### ✅ Maximum Accuracy
```bash
method=megaparse_vision + model_name=gpt-4o
```

### ⚡ Maximum Speed
```bash
method=unstructured + strategy=fast
```

### ⚖️ Best Balance
```bash
method=unstructured + strategy=auto + check_table=true + model_name=gpt-4o
```

### ❌ Don't Do This (Redundant)
```bash
# Vision already handles everything - extra params ignored/redundant
method=megaparse_vision + check_table=true + strategy=hi_res
```

---

## Error Codes

| Code | Message | Solution |
|------|---------|----------|
| 400 | Invalid format/corrupted file | Check file integrity |
| 413 | File too large | Reduce file size (limit depends on server/proxy configuration) |
| 503 | Low memory | Retry later |
| 500 | Internal error | Check logs |

---

## Health Check

```bash
curl http://localhost:8000/healthz
# Response: {"status": "ok"}
```

---

## Future Plan

Looking ahead, MegaParse can be extended with an MCP-based interface for AI agents. The architecture plan outlines an MCP server layer that would sit in front of the existing FastAPI service, expose parsing tools over the Model Context Protocol, and return Markdown or JSON results while keeping MegaParse as the document-parsing core behind a clean HTTP boundary.

```mermaid
graph LR
    subgraph "MCP Server"
        MCP[MCP Server]
        Tools[Tool Handlers]
        Client[Parser Client]
    end

    subgraph "Parser Service"
        subgraph "Azure OpenAI"
            LLM[LLM]
        end

        subgraph "Parser"
            API[FastAPI Endpoints]
            ParserCore[Parser Core]
            LLMAPI[LLM API]
        end
    end

    Agent[AI Agent] -->|HTTP/REST| MCP
    MCP --> Tools
    Tools --> Client
    ParserCore <--> LLMAPI
    LLMAPI <--> LLM
    API <--> ParserCore
    Client <--> API
    Client --> Tools
    Tools --> MCP
    MCP -->|Markdown/JSON| Agent
```
