---
title: "Purchase Order Solution - Data Processing"
owner: "Crowe AI Delivery Team"
last_updated: "2025-10-06"
classification: "Internal - Confidential"
tags: ["purchase-order", "data-processing", "technical", "pipeline"]
status: "Draft"
reviewer: "TBD"
completion: 85
code_reference:
  repo: "purchase-order-solution"
  branch: "main"
  files: ["/DCIOrderEntryAgent/Services/Extraction/", "/DCIOrderEntryAgent/Controllers/DocumentExtractionController.cs"]
---

# Purchase Order Solution - Data Processing

## Purpose

This document describes the end-to-end data processing pipeline for the Purchase Order Solution, detailing how construction order documents are ingested, classified, extracted, interpreted, and stored. The pipeline leverages AI-powered document processing to transform unstructured PDF documents into structured, validated data.

## Context

The data processing pipeline is the core workflow of the Purchase Order Solution, executing asynchronously to handle documents ranging from simple single-page orders to complex multi-page specifications. The pipeline integrates OpenAI's GPT-4 model for intelligent page classification and structured data extraction.

## Implementation

### Document Processing Pipeline Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                    1. Document Upload                            │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ - HTTP POST /api/DocumentExtraction                        │ │
│  │ - File validation (max 100MB)                              │ │
│  │ - Embedded PDF extraction                                  │ │
│  │ - Blob storage upload                                      │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│              2. Purchase Order & Job Creation                    │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ - Parse filename for PO ID and Customer ID                 │ │
│  │ - Find or create PurchaseOrder entity                      │ │
│  │ - Create ExtractionJob record                              │ │
│  │ - Queue background processing task                         │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│               3. PDF Page Extraction                             │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ IPageExtractor (PdfPageExtractor)                          │ │
│  │ - Split PDF into individual pages                          │ │
│  │ - Convert pages to base64-encoded images                   │ │
│  │ - Optimize image quality for AI processing                 │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│              4. AI-Powered Page Classification                   │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ IPageClassifier (LlmPageClassifier)                        │ │
│  │ - Send page image to OpenAI GPT-4                          │ │
│  │ - Classify as: SingleDoor, PairDoor, DutchDoor,           │ │
│  │   ThreeSideFrame, FlushFrame, KnockDownFrame,             │ │
│  │   SplitFrame, Summary, Unknown                             │ │
│  │ - Select appropriate extraction prompt template            │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│               5. Structured Data Extraction                      │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ IPageDataExtractor (LlmPageDataExtractor)                  │ │
│  │ - Load prompt template based on page type                  │ │
│  │ - Build dynamic JSON schema for structured output          │ │
│  │ - Send page image + prompt to OpenAI                       │ │
│  │ - Parse JSON response into typed models                    │ │
│  │ - Extract: doors, frames, hardware, dimensions, etc.       │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│             6. Hardware Interpretation                           │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ Interpretation Services:                                   │ │
│  │ - IDoorInterpretationService                               │ │
│  │ - IPairDoorInterpretationService                           │ │
│  │ - IDutchDoorInterpretationService                          │ │
│  │ - IFramePageInterpretationService                          │ │
│  │                                                             │ │
│  │ Maps hardware codes to DriveWorks specifications           │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│              7. Vetting & Validation                             │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ - Individual page vetting (per door/frame type)            │ │
│  │ - Assembly-level cross-page validation                     │ │
│  │ - Business rule compliance checks                          │ │
│  │ - Generate categorized vetting messages                    │ │
│  │   (Errors, Warnings, Info, Success)                        │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│              8. Data Persistence                                 │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ - Save PurchaseOrderLineDetails                            │ │
│  │ - Link extracted data to ExtractionJob                     │ │
│  │ - Store vetting results                                    │ │
│  │ - Update job status to "Completed" or "Failed"             │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│              9. Email Notification                               │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ - Generate extraction summary                              │ │
│  │ - Include vetting results and statistics                   │ │
│  │ - Format HTML email notification                           │ │
│  │ - Queue for delivery                                       │ │
│  └────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

### Supported Document Types

#### Supported Formats
- **PDF** (primary format, maximum 100MB)
- **Embedded PDFs** (automatically detected and extracted)

#### Supported Page Classifications
- **Door Types:**
  - SingleDoor - Standard single door specifications
  - PairDoor - Double door (pair) specifications
  - DutchDoor - Dutch door (split horizontal) specifications
  - BifoldDoor - Bifold door specifications

- **Frame Types:**
  - ThreeSideFrame - Three-sided frame specifications
  - FlushFrame - Flush frame specifications
  - KnockDownFrame - Knock-down frame specifications
  - SplitFrame - Split frame specifications

- **Other:**
  - Summary - Order summary pages
  - Unknown - Unclassified pages (handled gracefully)

### Data Extraction Process

#### 1. Filename Parsing
Extraction begins with parsing the document filename to identify the purchase order:

**Filename Pattern:**
```
{CustomerID}_{DriveWorksPOID}_{OptionalSuffix}.pdf
```

**Example:**
```
CUST12345_PO67890_Rev1.pdf
→ Customer ID: CUST12345
→ DriveWorks PO ID: PO67890
```

#### 2. Page Extraction (IPageExtractor)
**Service:** `PdfPageExtractor`

**Process:**
1. Loads PDF document from stream
2. Iterates through all pages
3. Converts each page to a base64-encoded image
4. Optimizes image resolution for AI processing
5. Returns collection of base64 image strings

**Performance:** Typically < 5 seconds for multi-page documents

#### 3. Page Classification (IPageClassifier)
**Service:** `LlmPageClassifier`

**Process:**
1. Sends page image to OpenAI GPT-4 Vision
2. Uses classification prompt to determine page type
3. Returns structured classification result with confidence
4. Maps classification to appropriate prompt template

**AI Model:** GPT-4 Vision (multimodal)
**Prompt:** Classification-specific system prompt
**Output:** Page type enumeration

#### 4. Structured Data Extraction (IPageDataExtractor)
**Service:** `LlmPageDataExtractor`

**Process:**
1. Loads prompt template based on page classification (from `/Prompts/` directory)
2. Constructs JSON schema for structured extraction
3. Sends page image + prompt to OpenAI
4. Receives structured JSON response
5. Deserializes into strongly-typed C# models

**Prompt Templates:**
- `SingleDoor.prompty`
- `PairDoor.prompty`
- `DutchDoor.prompty`
- `ThreeSideFrame.prompty`
- `FlushFrame.prompty`
- `KnockDownFrame.prompty`
- `SplitFrame.prompty`
- `Summary.prompty`

**Extracted Fields (Example - SingleDoor):**
```json
{
  "openingNumber": "string",
  "doorType": "string",
  "width": "number",
  "height": "number",
  "material": "string",
  "finish": "string",
  "hardware": ["array of hardware items"],
  "notes": "string"
}
```

#### 5. Hardware Interpretation
**Services:** Door and frame interpretation services map extracted hardware codes to DriveWorks-compatible specifications.

**Process:**
1. Parse hardware descriptions from extracted data
2. Match against DriveWorks hardware database
3. Resolve ambiguous hardware references
4. Validate hardware compatibility with door/frame type
5. Generate standardized hardware specifications

**Reference Data:** DriveWorks database (`DriveWorksDBContext`)

### Error Handling and Edge Cases

#### Low-Confidence Extractions
- Pages with classification confidence below threshold are flagged
- Vetting services generate warnings for review
- Data is still extracted but marked for manual verification

#### Missing or Incomplete Data
- Required fields missing → Error-level vetting messages
- Optional fields missing → Info-level vetting messages
- Extraction continues for all pages; partial data is preserved

#### Unsupported Page Types
- Pages classified as "Unknown" → Skipped gracefully
- Logged for review and potential prompt template expansion
- Does not fail entire extraction job

#### Embedded PDF Handling
- Automatically detected via `IEmbeddedPDFProcessor`
- Extracted and processed as separate pages
- Original and extracted PDFs stored in blob storage

### Data Storage

#### Database Entities
**PurchaseOrder:**
- DriveWorksPOID
- CustomerID
- Status (Queued, Processing, Completed, Failed)
- CreatedDate, ProcessedDate

**ExtractionJob:**
- JobId (GUID)
- PurchaseOrderId (FK)
- Status
- DocumentBlobUri
- CreatedDate, CompletedDate

**PurchaseOrderLineDetail:**
- Extracted door/frame data
- Hardware specifications
- Vetting results
- PageNumber, OpeningNumber

#### Blob Storage Structure
```
{container}/
  ├── original/
  │   └── {PONumber}_{timestamp}.pdf
  ├── embedded/
  │   └── {PONumber}_{embedded}_{timestamp}.pdf
  └── results/
      └── {JobId}_results.json
```

## Dependencies

### External Services
- **OpenAI API** - GPT-4 Vision for classification and extraction
- **Azure Blob Storage** - Document persistence
- **Azure SQL Database** - Structured data storage

### Internal Dependencies
- **DriveWorks Database** - Hardware reference data
- **Prompt Template Files** - AI extraction prompts (`.prompty` files)

## Testing

### Test Data
- Sample door and frame specification PDFs
- Multi-page documents with mixed page types
- Edge cases: low-quality scans, handwritten annotations, partial data

### Test Coverage
- Page extraction accuracy
- Classification accuracy by page type
- Extraction field completeness
- Hardware interpretation correctness
- End-to-end pipeline execution

### Performance Benchmarks
- **Single-page document**: 10-15 seconds
- **5-page document**: 30-45 seconds
- **10-page document**: 60-90 seconds
- **API response** (upload/queue): < 200ms

## Maintenance Notes

### Known Limitations
- **Maximum file size**: 100MB per document
- **OpenAI rate limits**: May affect high-volume processing
- **OCR quality**: Depends on source document image quality
- **Hardware matching**: Requires DriveWorks database connectivity

### Performance Optimization Opportunities
- Batch page processing (parallel API calls)
- Caching of hardware reference data
- Optimized image compression for faster uploads
- Prompt template versioning and A/B testing

### Future Enhancements
- Support for additional document formats (DOCX, images)
- Real-time progress updates during extraction
- Enhanced error recovery and retry logic
- Confidence score tuning per page type
- Automated retraining based on feedback

## References

### Related Wiki Pages
- [Overview](./01_Overview.md) - Solution overview
- [Architecture](./02_Architecture.md) - System architecture
- [Codebase Overview](./03_Codebase_Overview.md) - Detailed codebase structure
- [API Documentation](./04_API_Documentation.md) - REST API reference
- [Process Flow](./06_Process_Flow.md) - Process flow diagrams

### Source Code References
- Extraction Services: `purchase-order-solution/DCIOrderEntryAgent/Services/Extraction/`
- Page Extractor: `purchase-order-solution/DCIOrderEntryAgent/Services/Extraction/Implementations/PdfPageExtractor.cs`
- Page Classifier: `purchase-order-solution/DCIOrderEntryAgent/Services/Extraction/Implementations/LlmPageClassifier.cs`
- Data Extractor: `purchase-order-solution/DCIOrderEntryAgent/Services/Extraction/Implementations/LlmPageDataExtractor.cs`
- Prompt Templates: `purchase-order-solution/DCIOrderEntryAgent/Prompts/`

### External Documentation
- [OpenAI Vision API](https://platform.openai.com/docs/guides/vision)
- [Azure Blob Storage SDK](https://docs.microsoft.com/en-us/azure/storage/blobs/)

---

> **Note:** This documentation is generated from source references in the purchase-order-solution repository.
> For implementation changes, modify the code repository directly.
