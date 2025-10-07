---
title: "Purchase Order Validation Agent - Process Flow"
owner: "Crowe AI Team"
last_updated: "2025-10-07"
classification: "Internal - Confidential"
tags: ["purchase-order", "process-flow", "workflow", "architecture"]
status: "Published"
reviewer: "TBD"
completion: 100
code_reference:
  repo: "purchase-order-solution"
  branch: "main"
  last_synced: "2025-10-07"
---

# Purchase Order Validation Agent - Process Flow

> **Note:** This documentation is generated from source references.
> Do not edit or commit code changes here.
> For implementation changes, modify the code repository directly.

## Purpose

This document provides detailed process flow diagrams and descriptions for the Purchase Order Validation Agent, illustrating how documents move through extraction, vetting, and validation stages.

## Context

The Purchase Order Validation Agent automates the transformation of PDF purchase orders into validated, structured data ready for order entry. The process involves multiple stages of AI-powered extraction, business rule validation, and quality assurance.

---

## High-Level Process Overview

```mermaid
graph TB
    A[PDF Upload] --> B{Embedded PDF Check}
    B -->|Has Embedded| C[Extract Embedded PDF]
    B -->|No Embedded| D[Direct Processing]
    C --> D
    D --> E[Upload to Blob Storage]
    E --> F[Create Purchase Order Record]
    F --> G[Create Extraction Job]
    G --> H[Queue Background Task]
    H --> I[Return Job ID to Client]

    H --> J[Background: Page Extraction]
    J --> K[Background: Page Classification]
    K --> L[Background: Data Extraction]
    L --> M[Background: Vetting]
    M --> N[Background: Assembly Validation]
    N --> O[Background: Data Persistence]
    O --> P[Background: Email Notification]
    P --> Q[Mark Job Complete]

    style A fill:#e1f5ff
    style I fill:#c8e6c9
    style Q fill:#c8e6c9
    style M fill:#fff9c4
    style N fill:#fff9c4
```

---

## Detailed Process Flows

### 1. Document Upload and Initialization

```mermaid
sequenceDiagram
    participant Client
    participant API as DocumentExtractionController
    participant BlobStorage
    participant EmbeddedPDFProcessor
    participant DB as Database
    participant Queue as BackgroundTaskQueue

    Client->>API: POST /api/DocumentExtraction<br/>(PDF file)
    API->>EmbeddedPDFProcessor: ProcessDocumentForEmbeddedPdfs()
    EmbeddedPDFProcessor->>EmbeddedPDFProcessor: Scan for embedded PDFs
    alt Has Embedded PDFs
        EmbeddedPDFProcessor->>EmbeddedPDFProcessor: Extract and flatten
    end
    EmbeddedPDFProcessor-->>API: Return processed file path

    API->>BlobStorage: UploadFileAsync(filePath, container)
    BlobStorage-->>API: Blob URL

    API->>API: ExtractPurchaseOrderInfoFromFileName()<br/>(Parse DriveWorksPOID & CustomerID)
    API->>DB: FindByDriveWorksPOIDAndCustomerIDAsync()
    alt Existing PO Found
        DB-->>API: Existing PurchaseOrder
        API->>DB: UpdateAsync(PurchaseOrder)
    else New PO
        API->>DB: AddAsync(new PurchaseOrder)
        DB-->>API: New PurchaseOrder
    end

    API->>DB: CreateJobWithPurchaseOrderAsync()
    DB-->>API: ExtractionJob with JobID

    API->>Queue: QueueBackgroundWorkItem(processingTask)
    API-->>Client: 200 OK { JobId: "guid" }

    Note over Queue: Background processing begins asynchronously
```

**Key Operations**:
1. **Embedded PDF Detection** (`EmbeddedPDFProcessor.cs:91-97`): Scans uploaded files for nested PDFs commonly found in email attachments
2. **Blob Upload** (`BlobStorageService.cs`): Stores processed PDF for audit and reprocessing
3. **PO Identification** (`DocumentExtractionController.cs:672-703`): Parses filename format `{DriveWorksPOID}-{CustomerID}.pdf`
4. **Job Creation** (`OrderEntryExtractionJobRepository.cs`): Creates trackable job with unique GUID

---

### 2. Background Document Processing

```mermaid
sequenceDiagram
    participant Queue as QueuedHostedService
    participant Processor as IDocumentProcessor
    participant PageExtractor as IPageExtractor
    participant Classifier as IPageClassifier
    participant DataExtractor as IPageDataExtractor
    participant DB as Database

    Queue->>DB: UpdateJobStatusAsync(Processing)
    Queue->>Processor: ProcessDocumentAsync(stream)

    Processor->>PageExtractor: ExtractPages(pdfStream)
    loop For each page
        PageExtractor->>PageExtractor: Render page to PNG (300 DPI)
        PageExtractor->>PageExtractor: Save to temp file
    end
    PageExtractor-->>Processor: List<PageImage>

    loop For each page
        Processor->>Classifier: ClassifyPageAsync(pageImage)
        Classifier->>Classifier: Call GPT-4-Vision with<br/>classification prompt
        Classifier-->>Processor: PageType (Door, Frame, Summary)

        Processor->>DataExtractor: ExtractDataAsync(pageImage, pageType)
        DataExtractor->>DataExtractor: Select appropriate prompty template
        DataExtractor->>DataExtractor: Call GPT-4-Vision with<br/>structured extraction prompt
        DataExtractor-->>Processor: ExtractedPageDataBase
    end

    Processor-->>Queue: List<ExtractedPageDataBase>

    alt No pages extracted
        Queue->>DB: UpdatePurchaseOrderStatusAsync(Not Supported)
        Queue->>Queue: End processing
    end
```

**Key Operations**:

**Page Extraction** (`PdfPageExtractor.cs`):
- Uses `System.Drawing` or `SkiaSharp` for PDF rendering
- Configurable DPI (default 300 for OCR quality)
- Temporary file management with cleanup

**Page Classification** (`LlmPageClassifier.cs`):
- GPT-4-Vision multimodal analysis
- Few-shot prompting with example images
- Returns one of 20+ page types

**Data Extraction** (`LlmPageDataExtractor.cs`):
- Dynamic prompt selection via `DynamicPromptBuilder`
- JSON schema-based structured output
- Field-level confidence scoring

---

### 3. Vetting Process

```mermaid
graph TB
    subgraph "Page-Level Vetting"
        A[ExtractedPageData] --> B{Determine Page Type}
        B -->|Door| C[DoorVettingStrategy]
        B -->|Frame| D[FrameVettingStrategy]

        C --> C1[Select Door Type Strategy]
        C1 --> C2[SingleDoorVettingStrategy]
        C1 --> C3[PairDoorVettingStrategy]
        C1 --> C4[DutchDoorVettingStrategy]
        C1 --> C5[LeadLinedDoorVettingStrategy]
        C1 --> C6[BulletResistantDoorVettingStrategy]
        C1 --> C7[STCDoorVettingStrategy]

        D --> D1[Select Frame Type Strategy]
        D1 --> D2[ThreeSideFrameVettingStrategy]
        D1 --> D3[FourSidedFrameVettingStrategy]
        D1 --> D4[BorrowedLiteFrameVettingStrategy]
        D1 --> D5[PocketFrameVettingStrategy]
        D1 --> D6[FlushFrameVettingStrategy]
        D1 --> D7[Specialized Frame Strategies...]

        C2 --> E[VettingResult]
        C3 --> E
        C4 --> E
        C5 --> E
        C6 --> E
        C7 --> E
        D2 --> E
        D3 --> E
        D4 --> E
        D5 --> E
        D6 --> E
        D7 --> E
    end

    subgraph "Assembly-Level Vetting"
        F[All Pages] --> G[AssemblyVettingService]
        G --> G1[Door-Frame Compatibility]
        G --> G2[Hardware Compatibility]
        G --> G3[Dimensional Consistency]
        G --> G4[Assembly Completeness]
        G1 --> H[CrossPageVettingResult]
        G2 --> H
        G3 --> H
        G4 --> H
    end

    E --> I[Store Individual Results]
    H --> I
    I --> J[Aggregate to Purchase Order Status]

    style E fill:#fff9c4
    style H fill:#ffccbc
    style J fill:#c8e6c9
```

**Vetting Flow Details**:

**1. Page-Level Vetting** (`VettingService.cs:VetPageAsync()`):
```
For each ExtractedPageData:
  1. Determine page type (Door vs Frame)
  2. Route to appropriate vetting strategy
  3. Strategy selects sub-strategy based on door/frame type
  4. Execute validation rules:
     a. Dimensional constraints
     b. Material compatibility
     c. Hardware feasibility
     d. Code compliance (UL, STC, etc.)
  5. Generate VettingResult with messages
  6. Assign overall status: Pass/Fail/Warning
```

**2. Assembly-Level Vetting** (`AssemblyVettingService.cs:ValidateAssemblyAsync()`):
```
For entire purchase order:
  1. Match doors to frames by mark number
  2. Validate door-frame dimensional compatibility:
     - Frame must be 2" wider than door
     - Frame must be 2" taller than door
  3. Validate hardware compatibility:
     - Hinge count matches door size
     - Lock type compatible with door material
  4. Check assembly completeness:
     - Each door has matching frame
     - All required hardware specified
  5. Generate CrossPageVettingResult
```

**Vetting Message Types**:
- **Error**: Blocking issue, order cannot proceed (e.g., invalid dimensions)
- **Warning**: Non-blocking issue requiring review (e.g., unusual configuration)
- **Info**: Informational note (e.g., "Lead-lined door detected")
- **Success**: Validation passed (e.g., "Dimensions within tolerance")

---

### 4. Data Persistence Flow

```mermaid
sequenceDiagram
    participant BG as Background Task
    participant Repo as PurchaseOrderLineDetailRepository
    participant PORepo as PurchaseOrderRepository
    participant DB as Database

    loop For each ExtractedPageData
        BG->>Repo: SaveMultipleExtractedDataAsync()
        Repo->>Repo: Serialize ExtractedData to JSON
        Repo->>DB: INSERT PurchaseOrderLineDetail
        DB-->>Repo: LineID
    end

    BG->>BG: Extract OrderNumber from SummaryPage
    alt OrderNumber found
        BG->>PORepo: UpdateOrderNumberAsync(poID, orderNumber)
        PORepo->>DB: UPDATE PurchaseOrder SET OrderNumber
    end

    BG->>Repo: GetByPurchaseOrderIdAsync(poID)
    DB-->>Repo: List<PurchaseOrderLineDetail>

    loop For each line
        BG->>BG: Find matching VettingResult by PageNumber
        BG->>BG: Serialize VettingData (VettingResult + EmailContent) to JSON
        BG->>Repo: SaveVettingResultsAsync(lineID, vettingJson)
        Repo->>DB: UPDATE PurchaseOrderLineDetail SET VettingResults
    end

    BG->>PORepo: UpdatePurchaseOrderStatusAsync(poID, "Ready")
    PORepo->>DB: UPDATE PurchaseOrder SET PurchaseOrderStatus
```

**Data Model Mapping**:

**PurchaseOrderLineDetail**:
```
{
  LineID: int (PK),
  PurchaseOrderID: int (FK),
  PageNumber: int,
  LineNumber: int,
  ProductType: "Door" | "Frame" | "Hardware",
  ProductSubType: "Single" | "Pair" | "Three-Side" | ...,
  ExtractedData: JSON {
    MarkNumber: "101",
    DoorWidth: "3'-0\"",
    DoorHeight: "7'-0\"",
    // ... all extracted fields
  },
  VettingResults: JSON {
    VettingResult: { OverallStatus, Messages: [] },
    EmailContent: "..."
  },
  Status: "Pending" | "Validated" | "Error"
}
```

---

### 5. Email Notification Flow

```mermaid
graph TB
    A[VettingResults Complete] --> B[EmailService.GenerateVettingResultsEmailBodyAsync]
    B --> C{Has Summary Page?}

    C -->|Yes| D[Extract Order Info from Summary]
    C -->|No| E[Use PO Filename Info]

    D --> F[Build Email Template]
    E --> F

    F --> G[Add Header Section]
    G --> G1[Job ID]
    G --> G2[Order Number]
    G --> G3[Customer ID]
    G --> G4[Total Pages]

    G4 --> H[Add Results Summary Table]
    H --> H1[Total Doors]
    H --> H2[Total Frames]
    H --> H3[Error Count]
    H --> H4[Warning Count]

    H4 --> I[Loop: For Each Page]
    I --> I1[Page Number & Type]
    I --> I2[Mark Number]
    I --> I3[Overall Status Badge]
    I --> I4[Vetting Messages List]

    I4 --> J{Has Errors?}
    J -->|Yes| K[Highlight in Red]
    J -->|No| L[Highlight in Green]

    K --> M[Next Page]
    L --> M

    M -->|More Pages| I
    M -->|Done| N[Add Footer]

    N --> O[HTML Email Body Complete]
    O --> P[Store with VettingResults]

    style G fill:#e3f2fd
    style H fill:#fff9c4
    style I fill:#f3e5f5
    style O fill:#c8e6c9
```

**Email Template Structure**:

```html
<!DOCTYPE html>
<html>
<head>
    <style>
        .success { background-color: #c8e6c9; }
        .error { background-color: #ffcdd2; }
        .warning { background-color: #fff9c4; }
    </style>
</head>
<body>
    <h1>Purchase Order Extraction Results</h1>

    <div class="summary">
        <h2>Order Information</h2>
        <table>
            <tr><td>Job ID:</td><td>{JobID}</td></tr>
            <tr><td>Order Number:</td><td>{OrderNumber}</td></tr>
            <tr><td>Customer ID:</td><td>{CustomerID}</td></tr>
            <tr><td>Total Pages:</td><td>{PageCount}</td></tr>
        </table>
    </div>

    <div class="results">
        <h2>Vetting Summary</h2>
        <table>
            <tr><td>Total Doors:</td><td>{DoorCount}</td></tr>
            <tr><td>Total Frames:</td><td>{FrameCount}</td></tr>
            <tr><td>Errors:</td><td class="error">{ErrorCount}</td></tr>
            <tr><td>Warnings:</td><td class="warning">{WarningCount}</td></tr>
        </table>
    </div>

    <div class="pages">
        <h2>Page-by-Page Results</h2>

        <!-- For each page -->
        <div class="page success">
            <h3>Page {PageNumber}: {PageType}</h3>
            <p><strong>Mark Number:</strong> {MarkNumber}</p>
            <p><strong>Status:</strong> <span class="badge success">PASS</span></p>

            <h4>Vetting Messages:</h4>
            <ul>
                <li class="success">✓ Door dimensions are valid</li>
                <li class="success">✓ Hardware configuration is compatible</li>
            </ul>
        </div>

        <div class="page error">
            <h3>Page {PageNumber}: {PageType}</h3>
            <p><strong>Mark Number:</strong> {MarkNumber}</p>
            <p><strong>Status:</strong> <span class="badge error">FAIL</span></p>

            <h4>Vetting Messages:</h4>
            <ul>
                <li class="error">✗ Frame depth must be at least 4-3/4 inches</li>
                <li class="warning">⚠ Unusual hinge count for door size</li>
            </ul>
        </div>
    </div>

    <div class="footer">
        <p>This report was generated automatically by the DCI Order Entry Agent.</p>
        <p>Review timestamp: {Timestamp}</p>
    </div>
</body>
</html>
```

---

### 6. Error Handling and Recovery

```mermaid
stateDiagram-v2
    [*] --> Pending: Job Created
    Pending --> Processing: Background Task Starts

    Processing --> CheckingEmbeddedPDF
    CheckingEmbeddedPDF --> Failed: Embedded PDF Extraction Error
    CheckingEmbeddedPDF --> BlobUpload: Success

    BlobUpload --> Failed: Blob Upload Error
    BlobUpload --> PageExtraction: Success

    PageExtraction --> Failed: PDF Rendering Error
    PageExtraction --> PageClassification: Success

    PageClassification --> Failed: LLM API Error
    PageClassification --> DataExtraction: Success

    DataExtraction --> Failed: LLM API Error
    DataExtraction --> NotSupported: No Pages Extracted
    DataExtraction --> Vetting: Success

    Vetting --> Failed: Vetting Service Error
    Vetting --> DataPersistence: Success

    DataPersistence --> Failed: Database Error
    DataPersistence --> EmailGeneration: Success

    EmailGeneration --> Failed: Email Service Error
    EmailGeneration --> Completed: Success

    Failed --> [*]: Log Error, Update Status
    NotSupported --> [*]: Mark as Not Supported
    Completed --> [*]: Mark as Ready

    note right of Failed
        - Update ExtractionJob.JobStatus = "Failed"
        - Update PurchaseOrder.PurchaseOrderStatus = "Failed"
        - Store ErrorMessage in ExtractionJob
        - Log to Application Insights
        - Clean up temporary files
    end note

    note right of NotSupported
        - Update PurchaseOrder.PurchaseOrderStatus = "Not Supported"
        - Log warning for review
        - Clean up temporary files
    end note

    note right of Completed
        - Update ExtractionJob.JobStatus = "Completed"
        - Update PurchaseOrder.PurchaseOrderStatus = "Ready"
        - Set CompletedOn timestamp
        - Clean up temporary files
    end note
```

**Error Recovery Strategies**:

1. **Transient Errors (LLM API Rate Limits)**:
   - Exponential backoff: 1s, 2s, 4s, 8s, 16s
   - Max retries: 5
   - Fallback: Mark for manual processing

2. **Permanent Errors (Invalid PDF)**:
   - Mark job as "Failed"
   - Store error details for review
   - No automatic retry

3. **Partial Success (Some Pages Failed)**:
   - Continue processing successful pages
   - Mark failed pages with error status
   - Overall job status: "Completed with Warnings"

4. **Database Errors**:
   - Retry transaction up to 3 times
   - If persistent, mark job as "Failed"
   - Alert operations team

---

### 7. Status Lifecycle and Transitions

```mermaid
graph LR
    subgraph "PurchaseOrder Status"
        PO1[Pending] --> PO2[Processing]
        PO2 --> PO3[Ready]
        PO2 --> PO4[Failed]
        PO2 --> PO5[Not Supported]
        PO3 --> PO6[In Review]
        PO6 --> PO7[Approved]
        PO6 --> PO8[Rejected]
    end

    subgraph "ExtractionJob Status"
        EJ1[Pending] --> EJ2[Processing]
        EJ2 --> EJ3[Completed]
        EJ2 --> EJ4[Failed]
    end

    subgraph "LineDetail Status"
        LD1[Pending] --> LD2[Validated]
        LD1 --> LD3[Error]
        LD3 --> LD2
    end

    style PO3 fill:#c8e6c9
    style PO4 fill:#ffcdd2
    style PO5 fill:#ffe0b2
    style PO7 fill:#c8e6c9
    style PO8 fill:#ffcdd2
    style EJ3 fill:#c8e6c9
    style EJ4 fill:#ffcdd2
    style LD2 fill:#c8e6c9
    style LD3 fill:#ffcdd2
```

**Status Definitions**:

**PurchaseOrder.PurchaseOrderStatus**:
- **Pending**: Created, waiting for processing
- **Processing**: Background extraction in progress
- **Ready**: Extraction complete, ready for review
- **Failed**: Processing error occurred
- **Not Supported**: Document format not supported
- **In Review**: Manual review in progress
- **Approved**: Ready for order entry
- **Rejected**: Order rejected, not proceeding

**ExtractionJob.JobStatus**:
- **Pending**: Queued, not yet started
- **Processing**: Background task running
- **Completed**: Successfully completed
- **Failed**: Error during processing

**PurchaseOrderLineDetail.Status**:
- **Pending**: Not yet vetted
- **Validated**: Vetting passed
- **Error**: Vetting failed with blocking errors

---

### 8. Integration with DriveWorks

```mermaid
sequenceDiagram
    participant Agent as PO Validation Agent
    participant AgentDB as OrderEntryDBContext
    participant DW_DB as DriveWorksDBContext
    participant DW as DriveWorks System

    Agent->>AgentDB: Get validated PurchaseOrder
    AgentDB-->>Agent: PurchaseOrder with lines

    Agent->>DW_DB: Query DriveWorksSpecification<br/>(by CustomerID)
    DW_DB-->>Agent: Customer specifications

    Agent->>DW_DB: Query DriveWorksHardware<br/>(for hardware catalog)
    DW_DB-->>Agent: Hardware options

    Agent->>Agent: Map extracted data to<br/>DriveWorks specification format

    Agent->>DW: Create DriveWorks project<br/>(via API or file drop)
    DW-->>Agent: Project ID

    Agent->>AgentDB: Update PurchaseOrder<br/>with DriveWorksProjectID

    Note over DW: DriveWorks generates<br/>CAD drawings and BOMs

    DW->>Agent: Callback: Project Complete
    Agent->>AgentDB: Update PurchaseOrder status to "Ready for Manufacturing"
```

**DriveWorks Integration Points**:

1. **Customer Configuration Lookup**:
   - Query `DriveWorksCustomer` by `CustomerID`
   - Retrieve default preferences, pricing rules

2. **Hardware Catalog Mapping**:
   - Query `DriveWorksHardware` for valid hardware options
   - Validate extracted hardware against catalog

3. **Specification Mapping**:
   - Transform extracted door/frame data to DriveWorks specification format
   - Apply customer-specific rules and constraints

4. **Project Creation**:
   - **Option A**: File-based (CSV drop to watched folder)
   - **Option B**: API-based (DriveWorks API calls)

5. **Status Synchronization**:
   - Poll DriveWorks project status
   - Update PurchaseOrder status on completion

---

### 9. Checking Process (Business Rule Validation)

```mermaid
graph TB
    A[Validated Purchase Order] --> B[CheckingService.ExecuteChecking]

    B --> C{Select Rule Sets}
    C --> C1[Inventory Rules]
    C --> C2[Pricing Rules]
    C --> C3[Lead Time Rules]
    C --> C4[Customer Rules]
    C --> C5[Regulatory Rules]

    C1 --> D1[Check Material Availability]
    D1 --> D1A{In Stock?}
    D1A -->|Yes| E1[Pass]
    D1A -->|No| E2[Error: Material not available]

    C2 --> D2[Validate Pricing]
    D2 --> D2A{Within Threshold?}
    D2A -->|Yes| E1
    D2A -->|No| E3[Warning: Requires approval]

    C3 --> D3[Calculate Lead Time]
    D3 --> D3A{Meets Customer Deadline?}
    D3A -->|Yes| E1
    D3A -->|No| E3

    C4 --> D4[Apply Customer-Specific Rules]
    D4 --> D4A{Rules Met?}
    D4A -->|Yes| E1
    D4A -->|No| E2

    C5 --> D5[Check Regulatory Compliance]
    D5 --> D5A{Compliant?}
    D5A -->|Yes| E1
    D5A -->|No| E2

    E1 --> F[Aggregate Results]
    E2 --> F
    E3 --> F

    F --> G{Any Errors?}
    G -->|Yes| H[Mark PO as "Requires Review"]
    G -->|No| I{Any Warnings?}

    I -->|Yes| J[Mark PO as "Approved with Conditions"]
    I -->|No| K[Mark PO as "Approved"]

    style E1 fill:#c8e6c9
    style E2 fill:#ffcdd2
    style E3 fill:#fff9c4
    style K fill:#c8e6c9
    style H fill:#ffcdd2
    style J fill:#fff9c4
```

**Checking Rule Examples**:

**Inventory Rules**:
```csharp
if (!InventorySystem.IsInStock(door.Material, door.Dimensions))
{
    checkingErrors.Add(new CheckingRuleError
    {
        RuleId = "INV_001",
        Severity = "Error",
        Message = $"Material '{door.Material}' not in stock for dimensions {door.Dimensions}"
    });
}
```

**Pricing Rules**:
```csharp
if (door.IsLeadLined && estimatedPrice > customerPriceThreshold)
{
    checkingErrors.Add(new CheckingRuleError
    {
        RuleId = "PRICE_002",
        Severity = "Warning",
        Message = "Lead-lined door exceeds auto-approval threshold. Requires manager approval."
    });
}
```

**Lead Time Rules**:
```csharp
var calculatedLeadTime = LeadTimeCalculator.Calculate(door, frame, hardware);
if (calculatedLeadTime > purchaseOrder.RequestedDeliveryDate)
{
    checkingErrors.Add(new CheckingRuleError
    {
        RuleId = "LEAD_001",
        Severity = "Warning",
        Message = $"Estimated lead time ({calculatedLeadTime} days) exceeds requested delivery date"
    });
}
```

---

### 10. Reprocessing and Vetting Recalculation

```mermaid
sequenceDiagram
    participant User as User/System
    participant API as VettingRecalculationController
    participant Repo as PurchaseOrderLineDetailRepository
    participant Vetting as IVettingService
    participant DB as Database

    User->>API: POST /api/VettingRecalculation/{lineID}
    API->>Repo: GetByIdAsync(lineID)
    Repo->>DB: SELECT PurchaseOrderLineDetail
    DB-->>Repo: LineDetail with ExtractedData

    API->>API: Deserialize ExtractedData JSON<br/>to ExtractedPageDataBase

    API->>Vetting: VetPageAsync(extractedPageData)
    Vetting->>Vetting: Select appropriate vetting strategy
    Vetting->>Vetting: Execute validation rules
    Vetting-->>API: New VettingResult

    API->>API: Serialize VettingResult to JSON
    API->>Repo: SaveVettingResultsAsync(lineID, vettingJson)
    Repo->>DB: UPDATE PurchaseOrderLineDetail SET VettingResults

    API->>API: Determine new Status based on VettingResult
    alt VettingResult has errors
        API->>Repo: UpdateLineStatusAsync(lineID, "Error")
    else VettingResult passed
        API->>Repo: UpdateLineStatusAsync(lineID, "Validated")
    end

    API-->>User: 200 OK { VettingResult }
```

**Use Cases for Reprocessing**:

1. **Manual Data Correction**:
   - User corrects extracted field value in UI
   - System re-runs vetting to validate correction
   - Updates status accordingly

2. **Rule Updates**:
   - Vetting rules are updated in code
   - Admin triggers batch recalculation
   - All existing orders re-vetted with new rules

3. **False Positive Resolution**:
   - Vetting incorrectly flagged an error
   - Engineer reviews and determines valid
   - Override stored in database
   - Recalculation skips overridden rules

---

## Performance Optimization Strategies

### 1. Parallel Processing

**Current**: Sequential page processing
**Optimization**: Parallel page extraction and classification

```csharp
var tasks = pages.Select(async page => {
    var pageType = await classifier.ClassifyPageAsync(page);
    var extractedData = await extractor.ExtractDataAsync(page, pageType);
    return extractedData;
});

var results = await Task.WhenAll(tasks);
```

**Expected Improvement**: 3-5x faster for multi-page documents

### 2. Caching

**Strategy**: Cache DriveWorks catalog data (hardware, specifications)

```csharp
[MemoryCache(Duration = 3600)] // 1 hour
public async Task<List<DriveWorksHardware>> GetHardwareCatalogAsync()
{
    return await driveWorksContext.Hardwares.ToListAsync();
}
```

**Expected Improvement**: 50-100ms reduction per vetting operation

### 3. Database Indexing

**Recommended Indexes**:
```sql
CREATE INDEX IX_PurchaseOrder_DriveworksPOID_CustomerID
    ON PurchaseOrders (DriveworksPOID, CustomerID);

CREATE INDEX IX_ExtractionJob_JobID
    ON ExtractionJobs (JobID);

CREATE INDEX IX_LineDetail_PurchaseOrderID_PageNumber
    ON PurchaseOrderLineDetails (PurchaseOrderID, PageNumber);
```

**Expected Improvement**: 10-50ms reduction in query times

---

## Monitoring and Observability

### Key Metrics to Track

**Performance Metrics**:
- Average processing time per document
- Average processing time per page
- LLM API latency (classification, extraction)
- Vetting execution time

**Quality Metrics**:
- Classification accuracy rate
- Extraction confidence scores
- Vetting error rate by page type
- Manual correction rate

**Operational Metrics**:
- Jobs in queue depth
- Failed job count
- Retry count by error type
- Background task queue capacity utilization

### Application Insights Queries

**Average Processing Time**:
```kusto
traces
| where message contains "Completed processing for job"
| extend JobId = tostring(customDimensions.JobId)
| join (
    traces
    | where message contains "Background processing started for job"
    | extend JobId = tostring(customDimensions.JobId)
) on JobId
| project JobId, Duration = datetime_diff('second', timestamp, timestamp1)
| summarize avg(Duration), percentile(Duration, 95)
```

**Vetting Error Rate by Page Type**:
```kusto
customEvents
| where name == "VettingCompleted"
| extend PageType = tostring(customDimensions.PageType)
| extend Status = tostring(customDimensions.Status)
| summarize TotalCount = count(), ErrorCount = countif(Status == "Fail") by PageType
| extend ErrorRate = (ErrorCount * 100.0) / TotalCount
| order by ErrorRate desc
```

---

## References

- [Codebase Overview](03_Codebase_Overview.md) - Detailed service and model descriptions
- [API Documentation](04_API_Documentation.md) - REST API endpoint details
- [Architecture Overview](../../04_Solution_Architecture/00_Architecture_Overview.md) - System-level architecture
- [Developer Onboarding](../09_Developer_Onboarding.md) - Development setup and guidelines
