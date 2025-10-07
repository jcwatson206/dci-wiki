---
title: "Quoting Agent - Data Processing"
owner: "Crowe AI Team"
last_updated: "2025-10-07"
classification: "Internal - Confidential"
tags: ["quoting-agent", "data-processing", "extraction", "transformation", "persistence"]
status: "Published"
reviewer: "TBD"
completion: 100
provenance:
  generated_from: "code"
  generated_on: "2025-10-07"
  sources:
    - repo: "quoting-agent-solution"
      branch: "main"
      files:
        - "/src/DCIQuotingAgent.FunctionApp/Activities/ProcessFile.cs"
        - "/src/DCIQuotingAgent.FunctionApp/Activities/RouteForExtraction.cs"
        - "/src/DCIQuotingAgent.FunctionApp/Activities/PersistData.cs"
        - "/src/DCIQuotingAgent.AI/Services/QuoteExtractionService.cs"
---

# Quoting Agent - Data Processing

> **Note:** This documentation is generated from source references.
> Do not edit or commit code changes here.
> For implementation changes, modify the code repository directly.

## Purpose

This document describes the complete data processing pipeline for the DCI Quoting Agent, detailing how quote documents are transformed from raw PDF files into structured, validated, and priced database records.

## Context

The Quoting Agent processes RFQ (Request for Quote) documents through a multi-stage pipeline:
1. **File Processing** - PDF download, attachment extraction, and text extraction
2. **Data Extraction** - AI-powered field extraction using Azure OpenAI and external services
3. **Data Transformation** - Normalization, validation, and field mapping
4. **Persistence** - EAV model storage with complex attribute handling

---

## Stage 1: File Processing

### Purpose
Download PDF from Azure Blob Storage, extract embedded attachments, merge into single document, and upload processed result.

### Implementation
**File**: `ProcessFile.cs:24-467`

#### Input
```csharp
QuoteEventInfo
{
    BlobUrl: string,
    FileName: string,
    QuoteId: int,
    CustomerId: int
}
```

#### Process Flow

**1. Filename Parsing** (`ProcessFile.cs:65-137`)
```csharp
Regex Pattern: ^(?<qid>\d+)-(?<rev>[^.]+)\.
Example: "12345-1.pdf" → QuoteID: 12345, Revision: 1
```

**2. Quote/Version Creation** (`ProcessFile.cs:73-128`)
- Check if Quote exists by `DWQuoteID`
- If not exists: Create new Quote + QuoteVersion (VersionNo = 1)
- If exists: Mark old version `IsLatest = false`, create new version with incremented `VersionNo`
- Set initial status: `Processing`

**3. File Type Validation** (`ProcessFile.cs:140-155`)
```csharp
Supported: .pdf only
Not Supported: All other formats
Action on failure: Set QuoteVersion.Status = "NotSupported"
```

**4. PDF Download** (`ProcessFile.cs:176-184`)
```csharp
Source: Azure Blob Storage
Connection: BlobStorageConnectionString (env var)
Container: Parsed from URL or QuoteBlobContainer (env var)
Destination: Temp workspace /tmp/dci-quote/{guid}/
```

**5. Embedded File Detection** (`ProcessFile.cs:197-303`)

The system inspects PDF catalog for embedded files:

```csharp
// PDF structure inspection
var catalogDict = pdfDoc.GetCatalog().GetPdfObject();
var namesDict = catalogDict.GetAsDictionary(PdfName.Names);
var embeddedFilesDict = namesDict.GetAsDictionary(PdfName.EmbeddedFiles);
var embeddedNamesArray = embeddedFilesDict.GetAsArray(PdfName.Names);
```

**Supported Embedded Formats**:
- `.pdf` - merged directly
- `.rtf` - converted to PDF via `DocumentToPdf.RtfToPdf()`
- `.docx` - converted to PDF via `DocumentToPdf.DocxToPdf()`

**Merge Logic** (`ProcessFile.cs:216-299`):
1. Merge outer PDF pages first
2. For each attachment:
   - Extract byte stream from PDF embedded file spec
   - Convert to PDF if needed (RTF/DOCX → PDF)
   - Merge non-blank pages only (blank detection: no text + no images)
3. Output single merged PDF to `{filename}-processed.pdf`

**6. Blank Page Detection** (`ProcessFile.cs:421-448`)

```csharp
private static bool IsPageBlank(PdfDocument document, int pageNumber)
{
    // Text detection
    var strategy = new SimpleTextExtractionStrategy();
    string text = PdfTextExtractor.GetTextFromPage(page, strategy);
    if (!string.IsNullOrWhiteSpace(text)) return false;

    // Image detection
    var imageListener = new ImagePresenceListener();
    var processor = new PdfCanvasProcessor(imageListener);
    processor.ProcessPageContent(page);

    return !imageListener.HasImage;
}
```

**7. Page Count Enforcement** (`ProcessFile.cs:306-315`)
```
Maximum: 20 pages
Action on excess: Throw NotSupportedException
Status: NotSupported
```

**8. Upload Processed PDF** (`ProcessFile.cs:318-327`)
```
Destination: processed/{filename}-processed.pdf
Action: Upload to same blob container
Result: Return new blob URL
```

#### Output
```csharp
FileProcessingResult
{
    QuoteId: int?,
    VersionId: int?,
    FileName: string,
    BlobUrl: string  // URL to processed PDF
}
```

#### Error Handling
- `NotSupportedException`: Invalid file type or page count → Status: `NotSupported`
- Other exceptions: Processing failure → Status: `Failed`
- All errors update `QuoteVersion.Status` before throwing

**Code Reference**: `ProcessFile.cs:24-467`

---

## Stage 2: Data Extraction

### Purpose
Extract structured quote data from processed PDF using external classification service or AI extraction service.

### Implementation
**File**: `RouteForExtraction.cs:21-539`

#### Input
```csharp
FileProcessingResult
{
    QuoteId: int?,
    VersionId: int?,
    FileName: string,
    BlobUrl: string
}
```

#### Extraction Strategy Decision Tree

```
Is ExternalExtractionApiBaseUrl configured?
├─ YES → Try External Extraction API
│   ├─ Success → Parse JSON response → Extract via AI Service → Return
│   ├─ "Not Supported" → Fall back to AI-only extraction
│   ├─ "Failed" → Fall back to AI-only extraction
│   └─ Timeout (15 min) → Throw exception → Status: Failed
└─ NO → AI-only extraction (future implementation)
```

### External Extraction API Integration

**Configuration** (`RouteForExtraction.cs:70-72`):
```csharp
ExternalExtractionApiBaseUrl (env var)
ExternalExtractionApiClassifyPath (default: /api/QuoteProcessing/classify)
ExternalExtractionApiStatusPathFormat (default: /api/QuoteProcessing/{jobId})
ExternalExtractionAppendSas (boolean: append SAS token to blob URL)
ExternalExtractionAllowInsecureSSL (boolean: bypass SSL validation)
```

**Workflow** (`RouteForExtraction.cs:92-244`):

**1. Submit Classification Job**
```http
POST {ExternalExtractionApiBaseUrl}/api/QuoteProcessing/classify
Content-Type: application/json

{
  "blobUrl": "https://.../processed/12345-1-processed.pdf?sas=...",
  "fileName": "12345-1-processed.pdf"
}

Response 202:
{
  "jobId": "abc123-def456-..."
}
```

**2. Poll for Completion** (`RouteForExtraction.cs:118-243`)
```
Poll Timeout: 15 minutes
Poll Interval: 10 seconds
Poll Endpoint: GET /api/QuoteProcessing/{jobId}
```

**Status Response Structure**:
```json
{
  "jobId": "abc123",
  "status": "Completed",  // or "Processing", "Not Supported", "Failed"
  "message": "...",
  "pages": [
    {
      "pageNumber": 1,
      "lineNumber": 1,
      "pageCategory": "SingleDoor",
      "extractedJson": "{\"$type\":\"SingleDoor\",\"OpeningWidth\":36,...}"
    }
  ]
}
```

**3. Deserialize External Pages** (`RouteForExtraction.cs:263-310`)

The system uses `$type` discriminator to map JSON to concrete types:

```csharp
private static Type? ResolveModelType(string? modelType)
{
    return modelType switch
    {
        // Frames (14 types)
        "ThreeSideFrame" => typeof(ThreeSideFramePage),
        "ThreeSideWithSideliteFrame" => typeof(ThreeSideWithSideliteFramePage),
        "ThreeSideWithTransomFrame" => typeof(ThreeSideWithTransomFramePage),
        "ThreeSideWithSideliteAndTransomFrame" => typeof(ThreeSideWithSideliteAndTransomFramePage),
        "ThreeSideLeadLinedFrame" => typeof(ThreeSideLeadLinedFramePage),
        "ThreeSideFrameBulletResistantSingle" => typeof(ThreeSideFrameBulletResistantSinglePage),
        "ThreeSideSTCFrame" => typeof(ThreeSideSTCFramePage),
        "ThreeSideDoubleEgressFrame" => typeof(ThreeSideDoubleEgressFramePage),
        "DutchDoorFrame" => typeof(DutchDoorFramePage),
        "FlushFrame" => typeof(FlushFramePage),
        "PocketFrame" => typeof(PocketFramePage),
        "FourSidedFrame" => typeof(FourSidedFramePage),
        "BorrowedLiteFrame" => typeof(BorrowedLiteFramePage),
        "BorrowedLiteLeadLinedFrame" => typeof(BorrowedLiteLeadLinedFramePage),

        // Doors (6 types)
        "SingleDoor" => typeof(SingleDoorPage),
        "PairDoor" => typeof(PairDoorPage),
        "DutchDoor" => typeof(DutchDoorPage),
        "LeadLinedDoor" => typeof(LeadLinedDoorPage),
        "STCDoor" => typeof(STCDoorPage),
        "BulletResistantDoor" => typeof(BulletResistantDoorPage),

        _ => null
    };
}
```

**4. AI Extraction Service Call** (`RouteForExtraction.cs:132-136`)

External API returns pre-classified pages; AI extraction service processes them:

```csharp
var aiExtractor = context.InstanceServices.GetRequiredService<IQuoteExtractionService>();
var typedPages = DeserializeExternalPages(pagesArray, logger);
var rawJson = JsonSerializer.Serialize(typedPages);
extractionResult.Lines = await aiExtractor.ExtractAsync(rawJson);
```

**AI Extraction Workflow**:
- Input: Serialized `ExtractedPage[]` with typed models
- Process: Map typed models to `QuoteLine` entities
- Output: List of `QuoteLine` with attributes

### Post-Extraction Validation

**1. Field Defaulting** (`RouteForExtraction.cs:137`)
```csharp
extractionResult.Lines = LineValidator.FillInMissingFields(extractionResult.Lines);
```

Applies smart defaults for common missing fields.

**2. Minimum Field Validation** (`RouteForExtraction.cs:138`)
```csharp
var validationResult = LineValidator.ValidateLineMinimumFieldsDetailed(extractionResult.Lines);

ValidationResult
{
    HasAnyMissingFields: bool,
    ValidLineCount: int,
    InvalidLineCount: int,
    Lines: List<QuoteLine>  // with VettingMessages populated
}
```

**3. Status Update** (`RouteForExtraction.cs:140-156`)
```
If HasAnyMissingFields:
    QuoteVersion.Status = "MoreInfoRequired"
    DataExtractionResult.Status = "MoreInfoRequired"
    Continue processing (partial success)
Else:
    Continue to vetting
```

#### Output
```csharp
DataExtractionResult
{
    QuoteId: int?,
    VersionId: int?,
    Status: string?,  // "MoreInfoRequired" or null
    Lines: List<QuoteLine>
}
```

Each `QuoteLine`:
```csharp
{
    LineType: string,        // "DOOR" or "FRAME"
    Quantity: int?,
    Width: decimal?,
    Height: decimal?,
    DoorThickness: decimal?,
    MaterialType: string?,
    MaterialGauge: string?,
    FireLabel: string?,
    HingeType: string?,
    StrikeType: string?,
    LockType: string?,
    CoreType: string?,
    ProfileType: string?,
    JambDepth: decimal?,
    AddOns: List<AddOn>?,
    VettingMessages: List<string>?,  // From validation
    RawText: string,  // Original JSON
    IsPair: bool?
}
```

#### Error Handling
- External API timeout (15 min): Throw exception → Status: `Failed`
- External API returns "Not Supported": Fall back to AI extraction
- External API returns "Failed": Fall back to AI extraction
- `NotSupportedException` during extraction: Status: `NotSupported`
- Other exceptions: Status: `Failed`

**Code Reference**: `RouteForExtraction.cs:21-539`

---

## Stage 3: Data Transformation & Persistence

### Purpose
Transform extracted quote lines into normalized database entities using Entity-Attribute-Value (EAV) pattern with complex business logic for pair doors.

### Implementation
**File**: `PersistData.cs:16-607`

#### Input
```csharp
DataExtractionResult
{
    QuoteId: int?,
    VersionId: int?,
    Lines: List<QuoteLine>
}
```

### Transformation Logic

#### Line Type Normalization (`PersistData.cs:31-38`)

```csharp
private static string NormalizeLineTypeForStorage(
    bool isDoor,
    bool isFrame,
    string? rawLineType,
    string? doorTypeHint)
{
    if (isDoor) return "DOOR";
    if (isFrame) return "FRAME";
    if (rawLineType?.Contains("door", StringComparison.OrdinalIgnoreCase) == true) return "DOOR";
    if (doorTypeHint?.Contains("door", StringComparison.OrdinalIgnoreCase) == true) return "DOOR";
    return "FRAME";
}
```

**Logic**:
- Persisted `LineType` is always `DOOR` or `FRAME`
- Original line type (e.g., `STD`, `R`, `BR`, `VES`, `DUTCH`, `STICK`) is stored in `Construction` (doors) or as separate attribute (frames)

#### Fire Label Normalization (`PersistData.cs:18-29`)

```csharp
Format: {Material}-{Minutes} {Type}
Examples:
  Input: "90 min", Material: "WH" → Output: "WH-90 Door"
  Input: "1-1/2 hr" → Output: "WH-90 Frame"
  Input: "Not Rated" → Output: "Not Rated" (unchanged)
```

#### Pair Door Processing (`PersistData.cs:114-450`)

**Pair Detection**:
```csharp
if (src.IsPair == true)
```

**Width Adjustment** (`PersistData.cs:118`):
```csharp
decimal? adjustedWidth = src.Width.HasValue && src.Width.Value > 60m
    ? src.Width.Value / 2m
    : src.Width;
```
If total width > 60", divide by 2 to get individual door width.

**Split Logic**:

**Case 1: Has Both Lock and Strike** (`PersistData.cs:123-295`)
```
Create 2 lines:
  Line 1: StrikeType only, LockType = null, Quantity = original
  Line 2: LockType only, StrikeType = null, Quantity = original
```

**Case 2: Has Lock XOR Strike** (`PersistData.cs:297-449`)
```
Create 1 line:
  Quantity = original × 2
  Width = adjustedWidth (half if > 60")
  Keep whichever hardware exists (Lock or Strike)
```

### Attribute Mapping

#### Door Attributes (Ordered) (`PersistData.cs:182-200`, `332-353`)

```csharp
1.  Quantity
2.  Width
3.  Height
4.  DoorThickness
5.  CoreType
6.  Construction           // Stores original LineType (STD, R, BR, etc.)
7.  FireLabel              // Normalized
8.  Gauge                  // Appends " GA" if missing
9.  Material
10. Finish
11. HingeType
12. CloserType
13. LockType               // Only for line with lock
14. SecondaryLock          // Always null (placeholder)
15. SubType
16. StrikeType             // Only for pair doors, only for line with strike
```

#### Frame Attributes (Ordered) (`PersistData.cs:206-228`, `356-392`)

```csharp
1.  Quantity
2.  Width
3.  Height
4.  JambDepth
5.  ProfileType
6.  StrikeType
7.  SecondaryStrike        // Always null (placeholder)
8.  WeldType
9.  Gauge                  // Appends " GA" if missing
10. Material
11. FireLabel              // Normalized
12. HingeType
13. JambAnchorType
14. BaseAnchorType
15. Finish                 // Extra field
16. FrameType              // Extra field
17. SubType                // Extra field
```

#### Stick Frame Attributes (Additional) (`PersistData.cs:231-240`, `383-391`)

If `LineType == "STICK"`:
```csharp
StickType
JambFace1
JambFace2
HeadFace
MullionFace
SidelightWidth
TransomHeight
SillFace
```

#### Add-On Attributes (`PersistData.cs:269-280`, `424-434`, `568-579`)

```csharp
For each AddOn:
    AddOnID = index (1-based)
    Attributes:
        - AddOn          (AttrName, AddOnID: index, Value: "VisionLite")
        - AddOn_Quantity (AttrName, AddOnID: index, Value: "2")
        - AddOn_Height   (AttrName, AddOnID: index, Value: "12.5")
        - AddOn_Width    (AttrName, AddOnID: index, Value: "4")
```

### Database Persistence

#### Stored Procedure Call (`PersistData.cs:135-144`)

```csharp
var newLine = await quoteLineService.InsertQuoteLineAsync(
    quoteVersionId: quoteVersion.QuoteVersionID,
    rawText: src.RawText ?? string.Empty,
    quantity: src.Quantity ?? 0,
    listPrice: src.ListPrice,
    lineType: finalLineType,  // "DOOR" or "FRAME"
    vettingResults: src.VettingMessages != null && src.VettingMessages.Count > 0
        ? string.Join(" \n ", src.VettingMessages)
        : null
);
```

**Stored Procedure**: `sp_InsertQuoteLine`
- Atomically increments `DCILineCounter` global counter
- Returns `DCILineNumber` unique across all quotes
- Inserts `QuoteLine` record

#### Attribute Insertion (`PersistData.cs:290-293`)

```csharp
if (attributes.Count > 0)
{
    db.QuoteLineAttributes.AddRange(attributes);
}
await db.SaveChangesAsync();
```

**Bulk Insert**: All attributes for all lines inserted in single transaction.

### Data Model

#### QuoteLine Entity
```csharp
QuoteLine
{
    QuoteLineID: int (PK),
    QuoteVersionID: int (FK),
    DCILineNumber: int (Unique, global counter),
    RawText: string,
    Quantity: int,
    ListPrice: decimal?,
    LineType: string,  // "DOOR" or "FRAME"
    VettingResults: string?
}
```

#### QuoteLineAttribute Entity (EAV)
```csharp
QuoteLineAttribute
{
    AttrID: int (PK),
    QuoteLineID: int (FK),
    AttrName: string,
    AttrValue: string,
    AddOnID: int?  // NULL for regular attributes, 1-based for add-ons
}
```

**EAV Benefits**:
- Flexible schema: Add new attributes without schema changes
- Sparse data: Only store present attributes
- Grouping: `AddOnID` groups related add-on attributes

**EAV Example**:
```
QuoteLineID | AttrName        | AttrValue    | AddOnID
------------|-----------------|--------------|--------
100         | Width           | 36           | NULL
100         | Height          | 84           | NULL
100         | AddOn           | VisionLite   | 1
100         | AddOn_Quantity  | 2            | 1
100         | AddOn_Height    | 12.5         | 1
100         | AddOn_Width     | 4            | 1
100         | AddOn           | Louver       | 2
100         | AddOn_Quantity  | 1            | 2
```

#### Output
```csharp
PersistenceResult
{
    QuoteId: int?,
    VersionId: int?,
    Success: bool,
    Message: string  // e.g., "Persisted quote, version, and 12 line(s)."
}
```

#### Error Handling
- Invalid `QuoteId`: Return `Success = false`, `Message = "Invalid QuoteId"`
- Quote not found: Return `Success = false`, `Message = "Quote not found"`
- Database exceptions: Thrown and handled by orchestration

**Code Reference**: `PersistData.cs:16-607`

---

## Data Flow Summary

### End-to-End Data Transformation

```
1. RAW PDF
   ↓
   [ProcessFile: Download + Extract Attachments + Merge + Upload]
   ↓
2. PROCESSED PDF (single merged document, ≤20 pages)
   ↓
   [RouteForExtraction: External API Classification]
   ↓
3. TYPED JSON (ExtractedPage[] with $type discriminators)
   ↓
   [AI Extraction Service: Map to QuoteLine models]
   ↓
4. STRUCTURED MODELS (List<QuoteLine> with typed properties)
   ↓
   [LineValidator: Fill defaults + Validate minimum fields]
   ↓
5. VALIDATED MODELS (with VettingMessages)
   ↓
   [PersistData: Transform + Normalize + Split pairs]
   ↓
6. DATABASE RECORDS
   - Quote (1)
   - QuoteVersion (1)
   - QuoteLine (N, with DCILineNumber)
   - QuoteLineAttribute (M, EAV model)
```

### Data Quality Metrics

**Completeness Tracking**:
- `LineValidator.ValidateLineMinimumFieldsDetailed()` returns:
  - `ValidLineCount`: Lines with all required fields
  - `InvalidLineCount`: Lines missing required fields
  - `HasAnyMissingFields`: Boolean flag

**Status Propagation**:
```
MoreInfoRequired → Some lines missing fields → Quote can be edited and recalculated
NotSupported → File format or page count unsupported → Manual intervention required
Failed → Processing error → Retry or manual review
Priced → All lines complete and priced → Ready for approval
```

### Performance Characteristics

**File Processing**:
- PDF merge: O(N) pages, ~2-5 seconds per page
- Blank detection: O(N) pages, ~500ms per page
- Maximum processing time: ~2 minutes for 20 pages

**Data Extraction**:
- External API polling: 10-second intervals, 15-minute timeout
- Typical completion: 2-5 minutes
- AI extraction fallback: 1-3 minutes

**Persistence**:
- Atomic line counter increment: ~10ms per line
- Bulk attribute insert: ~50ms per 100 attributes
- Typical total time: 1-2 seconds for 20 lines

---

## References

- [Codebase Overview](03_Codebase_Overview.md) - Detailed service and model descriptions
- [API Documentation](04_API_Documentation.md) - REST API endpoint details
- [Process Flow](06_Process_Flow.md) - Orchestration workflow diagrams
- [Architecture Overview](../../04_Solution_Architecture/00_Architecture_Overview.md) - System-level architecture
