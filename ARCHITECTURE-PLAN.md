# MCP DocParse - Architecture Documentation

## Overview

MCP DocParse is a Model Context Protocol (MCP) server that provides document parsing capabilities to AI agents. It leverages MegaParse with Azure OpenAI LLM for high-accuracy document extraction into Markdown and JSON formats.

## 1. MegaParse Vision Architecture

The `megaparse_vision` method uses Azure OpenAI's LLM to parse documents with high accuracy, particularly for complex layouts, tables, and scanned content.

### MegaParse Vision Pipeline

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

**Key Components:**

- **Document Preprocessing**: Validates file format, extracts metadata, prepares for vision processing
- Image Conversion: Converts document pages to images suitable for vision model input
- LLM API: Performs OCR, layout detection, table understanding, and image analysis
- **Extraction**:
    1. Extracts text, tables, and structural elements from vision model output
    2. Identifies document hierarchy (headings, paragraphs, lists, tables)
- Output: Combines extracted content into structured JSON

### Unstructured Method Pipeline

```mermaid
graph LR
    XLS[XLS]
    DOC[DOC]
    PPT[PPT]
    Unstructured[Unstructured Parser]

    XLS --> Unstructured
    DOC --> Unstructured
    PPT --> Unstructured
    CSV --> Unstructured

    Unstructured -->|strategy: fast| Fast[Fast Parsing<br/>No OCR]
    Unstructured -->|strategy: hi_res| HiRes[Hi-Res Parsing<br/>OCR with Doctr]

    Fast --> Elements[Document Elements]
    HiRes --> Elements

    Elements --> Output[JSON Output]
```

**Key Components:**

- **Unstructured Parser**: Fast parser using Unstructured library for all document formats (PDF, DOCX, XLSX, PPTX, CSV, TXT, HTML, MD)
    - partition() Function: Core function from `unstructured` library that extracts document elements
- **Strategy Parameter**:
  - `auto`: Automatically determines best parsing approach
  - `fast`: Fast parsing without OCR
  - `hi_res`: High-resolution OCR with Doctr (for scanned documents)
- Document Elements: Extracts and converts to MegaParse blocks:
  - Title, Subtitle, Header, Footer → TitleBlock, SubTitleBlock, HeaderBlock, FooterBlock
  - NarrativeText, ListItem → TextBlock
  - Table → TableBlock (raw table text from unstructured library)
  - Image → ImageBlock
  - Formula, FigureCaption, etc. → TextBlock
- Output: Structured JSON with blocks containing text, bounding boxes, page ranges, and metadata

## 2. MegaParse Vision Data Flow

This diagram shows the internal data flow within MegaParse when processing a document using the `megaparse_vision` method.

```mermaid
sequenceDiagram
    participant API as MegaParse API
    participant Parser as Vision Parser
    participant Azure as Azure LLM

    API->>API: Receive POST /v1/file request
    API->>API: Validate request & extract parameters
    API->>Parser: Initialize MegaParse(method=megaparse_vision)

    Parser->>Parser: Preprocess document
    Parser->>Parser: Convert pages to images

    loop For each page/section
        Parser->>Azure: Send image + parsing instructions
        Azure->>Azure: Vision analysis (OCR, layout, tables)
        Azure-->>Parser: Structured content (text, tables, metadata)
    end

    Parser->>Parser: Assemble results
    Parser->>Parser: Apply structure analysis
    Parser-->>API: Document object or Markdown string

    API-->>API: Format JSON response {result: content}
```

**Data Flow Steps:**

1. **Request Reception**: MegaParse API receives POST request with document file and parameters
2. **Request Validation**: API validates file format, size, and parsing parameters
3. **Parser Initialization**: Vision parser is initialized with Azure OpenAI model configuration
4. **Document Preprocessing**: Document is validated and prepared for vision processing
5. **Image Conversion**: Document pages are converted to images suitable for vision model
6. **Vision Analysis Loop**: Each page/section is sent to Azure LLM for analysis
7. **Content Extraction**: Vision model returns structured content (text, tables, layout)
8. **Result Assembly**: Parser combines all extracted content into coherent output
9. **Structure Analysis**: Document hierarchy and formatting are applied
10. **Response Formatting**: Final result is formatted as JSON response

## 3. Tool Architecture

### Client Architecture

```mermaid
graph LR
    User[User Input]
    Monitor[Monitor Repo]
    Client[Parser Client]

    subgraph "Parser Service"
        subgraph "Parser"
            API[FastAPI Endpoints]
            ParserCore[Parser Core]
            LLMAPI[LLM API]
        end

        subgraph "Azure OpenAI"
            LLM[LLM]
        end
    end

    User --> Client
    Monitor --> Client
    Client -->|POST /v1/file| API
    API --> ParserCore
    ParserCore --> LLMAPI
    LLMAPI -->|Data/Prompts| LLM
    LLM -->|Structured Output| LLMAPI
    LLMAPI --> ParserCore
    ParserCore --> API
    API -->|JSON Response| Client
```

### MCP Service Architecture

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

### Deployment Architecture

```mermaid
graph LR
    subgraph "Docker Network: docparse-network"
        subgraph "Container: mcp-docparse"
            MCP[MCP Server<br/>Port 3000]
        end

        subgraph "Container: docparse-megaparse"
            MP[MegaParse Service<br/>Port 8000]
        end
    end

    subgraph "External"
        Agent[AI Agent]
        Azure[Azure OpenAI]
    end

    Agent -->|HTTP :3000| MCP
    MCP -->|HTTP :8000<br/>Internal Network| MP
    MP -->|HTTPS| Azure
```

**Deployment Details:**

- **Docker Compose**: Orchestrates both containers
- **Internal Network**: MCP server communicates with MegaParse via Docker network
- **Port Exposure**: Only MCP server port (3000) exposed to host
- **Health Checks**: Both containers have health check endpoints
- **Dependencies**: MCP server waits for MegaParse to be healthy before starting

## Key Design Patterns

### 1. Factory Pattern
- `MegaParseClientFactory`: Creates clients with proper authentication
- `ParserBuilder`: Constructs parsers based on method and configuration

### 2. Service Layer Pattern
- Business logic isolated in service classes
- Tools remain thin, delegating to services

### 3. Client-Server Separation
- MCP server (TypeScript) handles tool protocol and orchestration
- MegaParse service (Python) handles document parsing and AI integration
- Clean HTTP API boundary between layers

### 4. Error Handling Strategy
- Custom error classes for different failure modes
- Retry logic with exponential backoff for transient failures
- Comprehensive error mapping from HTTP status codes

### 5. Configuration Management
- Environment-based configuration
- Validation at startup
- Separate dev/prod modes (auth can be disabled for development)