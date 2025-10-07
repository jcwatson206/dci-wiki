---
title: "Quoting Agent - Process Flow"
owner: "Crowe AI Team"
last_updated: "2025-10-07"
classification: "Internal - Confidential"
tags: ["quoting-agent", "process-flow", "workflow", "durable-functions"]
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
        - "/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs"
        - "/src/DCIQuotingAgent.FunctionApp/Activities/*.cs"
        - "/src/DCIQuotingAgent.AI/Services/QuoteExtractionService.cs"
---

# Quoting Agent - Process Flow

> **Note:** This documentation is generated from source references.
> Do not edit or commit code changes here.
> For implementation changes, modify the code repository directly.

## Purpose

This document provides detailed process flow diagrams and descriptions for the DCI Quoting Agent, illustrating how quote documents move through extraction, validation, and pricing stages using Durable Functions orchestration.

## Context

The Quoting Agent uses Azure Durable Functions to implement a reliable, long-running workflow for processing RFQ PDFs. Each stage is implemented as an isolated activity, allowing for automatic retry, error handling, and horizontal scaling.

---

## High-Level Process Overview

```mermaid
graph TB
    A[PDF Upload to Blob Storage] --> B{Trigger Type}
    B -->|Event Grid| C[EventGridQuoteStarter]
    B -->|Manual HTTP| D[QuoteProcessingOrchestration_HttpStart]

    C --> E[Start Durable Orchestration]
    D --> E

    E --> F[QuoteProcessingOrchestration]

    F --> G[Activity: ProcessFile]
    G --> H[Activity: RouteForDataExtraction]
    H --> I[Activity: Vetting]
    I --> J[Activity: PersistData]
    J --> K[Activity: PriceQuote]
    K --> L[Orchestration Complete]

    style A fill:#e1f5ff
    style E fill:#fff9c4
    style L fill:#c8e6c9
    style F fill:#ffe0b2
```

---

## Detailed Process Flows

### 1. Document Upload and Orchestration Start

```mermaid
sequenceDiagram
    participant User
    participant Blob as Azure Blob Storage
    participant EG as Event Grid
    participant Trigger as EventGridQuoteStarter
    participant Client as Durable Task Client
    participant Orch as QuoteProcessingOrchestration

    User->>Blob: Upload PDF (12345-1.pdf)
    Blob->>EG: Emit BlobCreated Event
    EG->>Trigger: Route event to function

    Trigger->>Trigger: Parse event payload
    Trigger->>Trigger: Extract blob URL
    Trigger->>Trigger: Parse filename: 12345-1.pdf<br/>→ QuoteID: 12345, Revision: 1

    Trigger->>Trigger: Construct QuoteEventInfo{<br/>blobUrl, fileName, quoteId, customerId}

    Trigger->>Client: ScheduleNewOrchestrationInstanceAsync(<br/>"QuoteProcessingOrchestration", input)
    Client-->>Trigger: Orchestration Instance ID

    Trigger-->>EG: 200 OK (event processed)

    Note over Client,Orch: Orchestration starts in background
    Client->>Orch: Start orchestration with QuoteEventInfo
```

**Key Operations**:
1. **Blob Upload**: User or system uploads PDF to `quotes` container
2. **Event Grid Trigger** (`EventGridQuoteStarter.cs:12-50`): Automatically triggers on `BlobCreated` event
3. **Filename Parsing**: Extracts QuoteID and Revision from pattern `{QUOTEID}-{REVISION}.pdf`
4. **Orchestration Start**: Uses `DurableTaskClient` to start orchestration with 202 Accepted response

**Alternative Start (Manual HTTP)**:
```
HTTP POST /api/QuoteProcessingOrchestration_HttpStart
→ Immediate 202 Accepted with management URLs
→ Orchestration starts in background
```

**Code Reference**: `EventGridQuoteStarter.cs:12-50`, `QuoteProcessingOrchestration.cs:174-211`

---

### 2. Durable Orchestration Workflow

```mermaid
stateDiagram-v2
    [*] --> starting: Orchestration Created
    starting --> download_and_process_file: Parse Input

    download_and_process_file --> data_extraction: File Downloaded
    download_and_process_file --> download_failed: Error

    data_extraction --> not_supported: Format Not Supported
    data_extraction --> vetting: Data Extracted
    data_extraction --> extraction_failed: Error

    not_supported --> persist_to_sql: Save Status
    not_supported --> [*]: Complete

    vetting --> persist_to_sql: Validation Complete
    vetting --> vetting_failed: Error

    persist_to_sql --> price_quote: Data Saved
    persist_to_sql --> persist_failed: Error

    price_quote --> completed: All Lines Priced
    price_quote --> completed_with_missing_fields: Some Lines Missing Data
    price_quote --> pricing_failed: Error

    completed --> [*]
    completed_with_missing_fields --> [*]

    download_failed --> [*]: Log Error
    extraction_failed --> [*]: Log Error
    vetting_failed --> [*]: Log Error
    persist_failed --> [*]: Log Error
    pricing_failed --> [*]: Log Error

    note right of completed
        Quote ready for review
        All lines have prices
    end note

    note right of completed_with_missing_fields
        Quote partially complete
        Some lines need more info
        Complete lines are priced
    end note
```

**Orchestration Code**: `QuoteProcessingOrchestration.cs:16-172`

**Custom Status Updates**: Each stage calls `context.SetCustomStatus()` for monitoring
- Clients poll `statusQueryGetUri` to track progress
- Status visible in Azure Portal Durable Functions monitor

---

### 3. Activity: ProcessFile

```mermaid
sequenceDiagram
    participant Orch as Orchestration
    participant Activity as ProcessFile Activity
    participant Blob as Azure Blob Storage
    participant PDF as PdfTextLoader

    Orch->>Activity: CallActivityAsync(<br/>"ProcessFile", QuoteEventInfo)

    Activity->>Activity: Parse blob URL
    Activity->>Blob: Download PDF via BlobClient
    Blob-->>Activity: PDF byte stream

    Activity->>PDF: ExtractTextAsync(pdfStream)
    PDF->>PDF: Render PDF pages
    PDF->>PDF: Extract text per page
    PDF->>PDF: Concatenate all pages
    PDF-->>Activity: Extracted text string

    Activity->>Activity: Count pages
    Activity->>Activity: Construct FileProcessingResult{<br/>extractedText, pageCount, quoteId}

    Activity-->>Orch: Return FileProcessingResult
```

**Purpose**: Downloads blob and extracts text content

**Inputs**: `QuoteEventInfo` (blob URL, filename, IDs)

**Outputs**: `FileProcessingResult` (extracted text, page count, quote ID)

**Process**:
1. Parse blob URL to get container and blob name
2. Create `BlobClient` with connection string
3. Download blob stream
4. Call `PdfTextLoader.ExtractTextAsync()` to extract text from PDF
5. Count pages
6. Return structured result

**Error Handling**: If blob not found or PDF corrupt, throws exception → orchestration sets status to `download-and-process-file:failed`

**Code Reference**: `ProcessFile.cs`

---

### 4. Activity: RouteForDataExtraction (AI Extraction)

```mermaid
graph TB
    subgraph "RouteForDataExtraction Activity"
        A[FileProcessingResult] --> B[QuoteExtractionService]
        B --> C[Initialize Semantic Kernel]
        C --> D[Register AI Plugins]
        D --> E[Call ExtractionOrchestrator]
    end

    subgraph "Semantic Kernel Pipeline"
        E --> F[LineAnalyzerSkill]
        F --> F1[Identify Individual Lines]

        F1 --> G[FieldExtractionSkillJSON]
        G --> G1[Classify Page Type<br/>Door vs Frame]
        G1 --> G2[Extract Fields per Type<br/>Using .prompty Templates]

        G2 --> H[PairDoorDetectionSkill]
        H --> H1[Detect Paired Doors<br/>via Width & Config]

        H1 --> I[AddOnExtractionSkill]
        I --> I1[Extract Add-Ons<br/>Vision Lites, Louvers, etc.]
    end

    I1 --> J[Parse LLM Responses]
    J --> K[Construct Typed Models]
    K --> L[DataExtractionResult]

    style A fill:#e1f5ff
    style L fill:#c8e6c9
    style B fill:#fff9c4
    style E fill:#ffe0b2
```

**Purpose**: Orchestrates AI-powered extraction using Semantic Kernel

**Inputs**: `FileProcessingResult` (text)

**Outputs**: `DataExtractionResult` (structured quote lines)

**Semantic Kernel Skills**:

#### **LineAnalyzerSkill** (`AI/Skills/LineAnalyzerSkill.cs`)
```
Input: Full document text
Process: LLM identifies line boundaries using structural cues
Output: Array of individual line texts
```

#### **FieldExtractionSkillJSON** (`AI/Skills/FieldExtractionSkillJSON.cs:18-90`)
```
Input: Line text
Process:
  1. Classify page type (Door/Frame/Dutch/LeadLined/etc.)
  2. Load appropriate .prompty template
  3. Call Azure OpenAI with JSON schema
  4. Parse structured response
Output: Typed field dictionary (Width, Height, Material, etc.)
```

**Supported Page Types**:
- Doors: `SingleDoor`, `PairDoor`, `DutchDoor`, `LeadLinedDoor`, `BulletResistantDoor`, `STCDoor`
- Frames: `ThreeSideFrame`, `FourSideFrame`, `BorrowedLiteFrame`, `PocketFrame`, `FlushFrame`
- Frame Variants: With Sidelight, Transom, or both

#### **PairDoorDetectionSkill** (`AI/Skills/PairDoorDetectionSkill.cs:15-60`)
```
Input: Extracted door data
Logic:
  - Check for "Pair" keyword in configuration
  - Check for double-width (> 48 inches)
  - Check for "2-Door" or "Double" indicators
Output: Boolean IsPair flag
```

#### **AddOnExtractionSkill** (`AI/Skills/AddOnExtractionSkill.cs:12-70`)
```
Input: Line text
Process: LLM identifies hardware add-ons
Detected Add-Ons:
  - Vision lites (with dimensions)
  - Louvers
  - Bumpers
  - Custom cutouts
  - Weatherstripping
Output: List of add-on names with optional dimensions
```

**Error Handling**:
- If LLM API times out: Retry with exponential backoff (3 attempts)
- If no pages extracted: Mark as "NotSupported" status
- If partial extraction fails: Continue with valid lines

**Code Reference**: `RouteForExtraction.cs`, `QuoteExtractionService.cs:25-120`

---

### 5. Activity: Vetting

```mermaid
graph TB
    A[DataExtractionResult] --> B{For Each Line}

    B --> C[Validate Required Fields]
    C --> C1{All Fields Present?}
    C1 -->|Yes| D[Validate Dimensions]
    C1 -->|No| E1[Add Warning: Missing Fields]

    D --> D1{Valid Dimensions?}
    D1 -->|Yes| F[Validate Material Compatibility]
    D1 -->|No| E2[Add Error: Invalid Dimensions]

    F --> F1{Compatible?}
    F1 -->|Yes| G[Validate Hardware]
    F1 -->|No| E3[Add Warning: Material Issue]

    G --> G1{Valid Hardware?}
    G1 -->|Yes| H[Line Passed]
    G1 -->|No| E4[Add Warning: Hardware Issue]

    E1 --> I[Aggregate Results]
    E2 --> I
    E3 --> I
    E4 --> I
    H --> I

    I --> J{Any Errors?}
    J -->|Yes| K[VettingResult{Success: false}]
    J -->|No| L[VettingResult{Success: true}]

    K --> M[Update Line.VettingMessages]
    L --> M

    M --> N[Return VettingResult]

    style H fill:#c8e6c9
    style K fill:#ffcdd2
    style L fill:#c8e6c9
    style N fill:#e1f5ff
```

**Purpose**: Validates extracted data against business rules

**Inputs**: `DataExtractionResult`

**Outputs**: `VettingResult` (success/failure, messages per line)

**Validation Rules** (currently implemented as pass-through with placeholders):

1. **Required Field Validation**:
   - Door: Width, Height, DoorThickness, Material
   - Frame: Width, Height, JambDepth, ProfileType

2. **Dimensional Constraints**:
   - Door width: 24" - 48" (standard)
   - Door height: 80" - 96" (standard)
   - Door thickness: 1.375" - 2.25"

3. **Material Compatibility**:
   - Wood doors: compatible with all frames
   - Steel doors: requires steel or wood frame
   - Aluminum doors: requires aluminum frame

4. **Hardware Feasibility**:
   - Hinge count matches door size
   - Lock type compatible with door material

**Current Status**: Vetting returns success for all lines; detailed validation is a placeholder for future enhancement

**Code Reference**: `Vetting.cs:10-30`

---

### 6. Activity: PersistData

```mermaid
sequenceDiagram
    participant Orch as Orchestration
    participant Activity as PersistData Activity
    participant DB as QuoteDbContext
    participant Counter as DCILineCounter

    Orch->>Activity: CallActivityAsync(<br/>"PersistData", DataExtractionResult)

    Activity->>DB: Find or Create Quote
    DB-->>Activity: Quote entity

    Activity->>DB: Create QuoteVersion{<br/>QuoteId, VersionNo, Status: "Extracted"}
    DB-->>Activity: QuoteVersion entity

    loop For Each Extracted Line
        Activity->>Counter: Get Next DCILineNumber
        Counter-->>Activity: LineNumber (incremented)

        Activity->>DB: Create QuoteLine{<br/>VersionId, DCILineNumber, RawText, Quantity, LineType}
        DB-->>Activity: QuoteLine entity

        loop For Each Extracted Field
            Activity->>DB: Create QuoteLineAttribute{<br/>QuoteLineId, AttrName, AttrValue, AddOnID}
        end

        loop For Each Add-On
            Activity->>DB: Create QuoteLineAttribute{<br/>AttrName: "AddOn", AddOnID: N}
            Activity->>DB: Create QuoteLineAttribute{<br/>AttrName: "AddOn_Quantity", AddOnID: N}
            Note over Activity: Dimensions optional:<br/>AddOn_Height, AddOn_Width
        end
    end

    Activity->>DB: SaveChangesAsync()
    DB-->>Activity: Changes saved

    Activity->>Activity: Construct PersistenceResult{<br/>quoteId, versionId, lineCount}

    Activity-->>Orch: Return PersistenceResult
```

**Purpose**: Saves extracted quote data to Azure SQL Database

**Inputs**: `DataExtractionResult`

**Outputs**: `PersistenceResult` (quote ID, version ID, line count)

**Entity Relationships Created**:
```
Quote (1)
  ↓ (Has Many)
QuoteVersion (1)
  ↓ (Has Many)
QuoteLine (1)
  ↓ (Has Many)
QuoteLineAttribute (N)
```

**DCILineCounter** (`Data/Entities/DCILineCounter.cs`):
- Global counter for sequential line numbers
- Atomic increment via SQL stored procedure
- Ensures unique line numbers across all quotes

**Attribute Structure**:
- **Regular Attributes**: `AttrName = "Width"`, `AttrValue = "36"`, `AddOnID = null`
- **Add-On Attributes**: `AttrName = "AddOn"`, `AttrValue = "VisionLite"`, `AddOnID = 1`
- **Add-On Dimensions**: `AttrName = "AddOn_Height"`, `AttrValue = "12.5"`, `AddOnID = 1`

**Code Reference**: `PersistData.cs:15-80`

---

### 7. Activity: PriceQuote

```mermaid
graph TB
    subgraph "PriceQuote Activity"
        A[DataExtractionResult] --> B[Load QuoteLines from DB]
        B --> C{For Each Line}

        C --> D[BaseItemCodeBuilder]
        D --> D1[Generate Item Code<br/>e.g., D-WD-36-84-175]

        D1 --> E[Lookup ItemPrice]
        E --> E1{Price Found?}
        E1 -->|Yes| F[Get Base Price]
        E1 -->|No| F1[Log Warning: No Price]

        F --> G[Process Add-Ons]
        G --> G1[DoorAddOnCodeBuilder /<br/>FrameAddOnCodeBuilder]
        G1 --> G2[Calculate Add-On Prices]

        G2 --> H[Apply Rule Adjustments]
        H --> H1[Quantity Discounts]
        H --> H2[Material Surcharges]
        H --> H3[Size-Based Pricing]

        H3 --> I[Create QuoteLinePrice Records]
        I --> I1[Base Item Price]
        I --> I2[Add-On Prices]
        I --> I3[Rule Adjustments]

        I3 --> J[Calculate Totals]
        J --> J1[Sum All Components]
        J1 --> K[Update QuoteLine<br/>TotalPrice & FinalPrice]
    end

    K --> L[Update QuoteVersion Status]
    L --> L1{Any Missing Fields?}
    L1 -->|Yes| M[Status: MoreInfoRequired]
    L1 -->|No| N[Status: Priced]

    M --> O[Return PricingResult]
    N --> O

    style A fill:#e1f5ff
    style O fill:#c8e6c9
    style F fill:#fff9c4
    style K fill:#c8e6c9
```

**Purpose**: Calculates prices for all quote lines using complex pricing logic

**Inputs**: `DataExtractionResult`

**Outputs**: `PricingResult` (total price, line prices, adjustments)

**Pricing Components**:

#### **1. Base Item Price** (`PricingLogic.cs:30-200`)
```
Item Code Format: {Category}-{Material}-{Width}-{Height}-{Thickness}
Example: D-WD-36-84-175 (Door, Wood, 36", 84", 1.75")

Lookup: ItemPrice table by ItemCode
Result: Base price (e.g., $450.00)
```

#### **2. Add-On Pricing** (`DoorAddOnCodeBuilder.cs:20-150`, `FrameAddOnCodeBuilder.cs:18-120`)

**Door Add-Ons** (from `DoorAddOnCatalog.cs`):
- Vision Lite: $50 + $5/sq ft
- Louver: $35 + $3/sq ft
- Bumper: $25 (fixed)
- Custom Cutout: Tiered by size (small: $40, medium: $75, large: $120)

**Frame Add-Ons**:
- Sidelight: $150 + material cost
- Transom: $120 + material cost
- Borrowed Lite: $200 + glass cost
- Reinforcement: $80 (fixed)

**Add-On Code Format**: `{ItemCode}-AO-{AddOnType}-{Dimensions}`
Example: `D-WD-36-84-175-AO-VL-12x4` (Vision Lite, 12" x 4")

#### **3. Rule Adjustments**

**Quantity Discounts**:
- 1-5 units: 0%
- 6-10 units: 5%
- 11-20 units: 10%
- 21+ units: 15%

**Material Surcharges**:
- Stainless steel: +30%
- Exotic wood: +50%
- Aluminum: +10%

**Size-Based Pricing**:
- Oversize door (> 48" width or > 96" height): +25%
- Custom thickness (> 2"): +15%

**Complexity Adjustments**:
- Bullet-resistant: +200%
- Lead-lined: +150%
- STC-rated: +75%

#### **4. Price Component Storage** (`QuoteLinePrice` entity)

Each pricing component is stored as a separate row:
```
ComponentType: "BaseItem"
ItemCode: "D-WD-36-84-175"
Description: "36x84 1.75\" Wood Door"
Quantity: 1
UnitPrice: 450.00
TotalPrice: 450.00
```

```
ComponentType: "AddOn"
ItemCode: "D-WD-36-84-175-AO-VL-12x4"
Description: "Vision Lite 12x4"
Quantity: 2
UnitPrice: 74.00
TotalPrice: 148.00
```

```
ComponentType: "RuleAdjustment"
ItemCode: "QTY_DISCOUNT_10"
Description: "10% Quantity Discount (10 units)"
Quantity: 1
UnitPrice: -59.80
TotalPrice: -59.80
```

**Final Price Calculation**:
```
TotalPrice = BaseItem + Sum(AddOns) + Sum(RuleAdjustments)
FinalPrice = TotalPrice (stored in QuoteLine)
```

**Code Reference**: `PriceQuote.cs:18-70`, `PricingLogic.cs:30-200`

---

### 8. Orchestration Completion

```mermaid
graph TB
    A{Pricing Complete} --> B{Check Flags}

    B --> C{hasMoreInfoRequired?}
    C -->|Yes| D[Set CustomStatus:<br/>"completed-with-missing-fields"]
    C -->|No| E{VettingResult.Success?}

    E -->|false| F[Set CustomStatus:<br/>"vetting-failed"]
    E -->|true| G[Set CustomStatus:<br/>"completed"]

    D --> H[Return PersistenceResult]
    F --> H
    G --> H

    H --> I[Update QuoteVersion Status]
    I --> I1{Final Status?}

    I1 -->|MoreInfoRequired| J[Status: MoreInfoRequired]
    I1 -->|VettingFailed| K[Status: VettingFailed]
    I1 -->|Successful| L[Status: Priced]

    J --> M[Client Polls Status]
    K --> M
    L --> M

    M --> N[Retrieve Output from<br/>orchestration.output]

    style G fill:#c8e6c9
    style L fill:#c8e6c9
    style D fill:#fff9c4
    style F fill:#ffcdd2
    style K fill:#ffcdd2
```

**Orchestration Output** (stored in Durable Functions state):
```json
{
  "quoteId": 12345,
  "versionId": 1,
  "lineCount": 10,
  "message": "Processing completed successfully"
}
```

**QuoteVersion Status Values**:
- `Pending` - Created, not yet processed
- `Processing` - Orchestration in progress
- `Extracted` - Data extracted, not yet priced
- `Priced` - Successfully priced
- `MoreInfoRequired` - Some lines missing fields
- `VettingFailed` - Business rule validation failed
- `NotSupported` - Document format not supported
- `Failed` - Processing error

**Code Reference**: `QuoteProcessingOrchestration.cs:156-172`

---

## Recalculation Flow

### POST /api/quotes/{quoteId}/recalculate

```mermaid
graph TB
    A[HTTP Request] --> B[Load Latest Version]
    B --> C[Create New Version]
    C --> C1[Increment VersionNo]
    C --> C2[Mark Old Version IsLatest=false]
    C --> C3[Set New Version IsLatest=true]

    C3 --> D[Clone Lines & Attributes]
    D --> D1[Copy QuoteLine records]
    D --> D2[Copy QuoteLineAttribute records]
    D --> D3[Preserve AddOnID groupings]

    D3 --> E[Fill Missing Fields]
    E --> E1[LineValidator.FillInMissingFields]
    E1 --> E2[Apply defaults for common fields]
    E2 --> E3[Upsert values back to attributes]

    E3 --> F[Validation]
    F --> F1[LineValidator.ValidateLineMinimumFields]
    F1 --> F2{All Fields Present?}
    F2 -->|No| G1[Flag lines with missing fields]
    F2 -->|Yes| G2[Mark all lines valid]

    G1 --> H[Vetting]
    G2 --> H
    H --> H1[Vetting.Run activity]
    H1 --> H2[Validate business rules]
    H2 --> H3[Store vetting messages]

    H3 --> I[Pricing]
    I --> I1[PricingLogic.CalculatePriceAsync]
    I1 --> I2[Calculate prices for valid lines]
    I2 --> I3[Skip lines with missing fields]

    I3 --> J{Determine Final Status}
    J --> J1{hasAnyMissingFields?}
    J1 -->|Yes| K[Status: MoreInfoRequired]
    J1 -->|No| J2{VettingResult.Success?}
    J2 -->|false| L[Status: VettingFailed]
    J2 -->|true| M[Status: Successful]

    K --> N[Return Response]
    L --> N
    M --> N

    N --> O{HTTP Response}
    O --> P[200 OK with details]

    style M fill:#c8e6c9
    style K fill:#fff9c4
    style L fill:#ffcdd2
    style P fill:#c8e6c9
```

**Purpose**: Re-runs validation and pricing after manual attribute edits

**Key Features**:
1. **Version Preservation**: Creates new version, keeps old version intact
2. **Field Defaulting**: Applies smart defaults for missing common fields
3. **Validation Before Pricing**: Skips pricing for lines with missing required fields
4. **Vetting Integration**: Runs business rule validation before pricing
5. **Partial Success**: Prices complete lines even if some lines have issues

**Code Reference**: `RecalculateQuote.cs:30-482`

---

## Error Handling Flow

```mermaid
graph TB
    A{Error Occurs} --> B{Which Stage?}

    B -->|ProcessFile| C[Orchestration Catches Exception]
    B -->|RouteForDataExtraction| C
    B -->|Vetting| C
    B -->|PersistData| C
    B -->|PriceQuote| C

    C --> D[Log Error to Application Insights]
    D --> D1[Include: QuoteId, Stage, Exception Details]

    D1 --> E[Set CustomStatus]
    E --> E1[Format: stage:failed]
    E1 --> E2[Example: data-extraction:failed]

    E2 --> F[Update QuoteVersion Status]
    F --> F1[Status: Failed]

    F1 --> G[Orchestration Terminates]
    G --> G1[runtimeStatus: Failed]

    G1 --> H[Client Polls Status]
    H --> I[Receives Error Details]
    I --> I1[customStatus.stage]
    I --> I2[customStatus.details]

    I2 --> J{Retry Strategy}
    J -->|Transient Error| K[Automatic Retry<br/>Durable Functions]
    J -->|Permanent Error| L[Manual Intervention<br/>or Resubmit]

    K --> K1{Retry Successful?}
    K1 -->|Yes| M[Continue Processing]
    K1 -->|No| L

    style C fill:#ffcdd2
    style G1 fill:#ffcdd2
    style M fill:#c8e6c9
```

**Error Categories**:

**1. Transient Errors** (auto-retry):
- Azure OpenAI API timeout
- SQL connection timeout
- Blob storage temporary unavailability

**2. Permanent Errors** (no retry):
- Invalid blob URL
- Corrupt PDF
- Unsupported document format
- Missing required configuration

**3. Business Errors** (complete with warnings):
- Missing fields detected during validation
- Vetting rules failed
- No matching price catalog

**Retry Configuration** (Durable Functions default):
- Max retry attempts: 5
- Backoff: Exponential (1s, 2s, 4s, 8s, 16s)
- Total timeout: 10 minutes per activity

**Code Reference**: `QuoteProcessingOrchestration.cs:57-62, 88-93, etc.`

---

## Performance Optimization Strategies

### 1. Parallel Processing

**Current**: Sequential activity execution
**Optimization**: Parallel vetting for independent lines

```csharp
var vettingTasks = extractedLines.Select(line =>
    context.CallActivityAsync<VettingResult>("VetLine", line)
);
var results = await Task.WhenAll(vettingTasks);
```

**Expected Improvement**: 3x faster for 10+ line quotes

### 2. Semantic Kernel Caching

**Strategy**: Cache LLM responses for identical line text

```csharp
[MemoryCache(Duration = 3600)] // 1 hour
public async Task<ExtractedFields> ExtractFieldsAsync(string lineText, PageType pageType)
{
    // LLM call
}
```

**Expected Improvement**: 80% reduction in LLM API calls for duplicate lines

### 3. Database Batch Operations

**Current**: Individual attribute inserts
**Optimization**: Bulk insert attributes

```csharp
db.QuoteLineAttributes.AddRange(allAttributes);
await db.SaveChangesAsync(); // Single roundtrip
```

**Expected Improvement**: 50% reduction in database time

---

## Monitoring and Observability

### Key Metrics to Track

**Performance Metrics**:
- Orchestration duration (end-to-end)
- Activity duration per type
- LLM API latency (per skill)
- Database operation latency

**Quality Metrics**:
- Extraction accuracy rate
- Field completion rate
- Vetting pass rate
- Pricing success rate

**Operational Metrics**:
- Orchestration start rate
- Failed orchestration count
- Retry count by error type
- Active orchestration count

### Application Insights Queries

**Average Orchestration Duration**:
```kusto
traces
| where message contains "Orchestration completed"
| extend Duration = todouble(customDimensions.DurationSeconds)
| summarize avg(Duration), percentile(Duration, 95) by bin(timestamp, 1h)
```

**Failure Rate by Stage**:
```kusto
traces
| where customStatus contains "failed"
| extend Stage = tostring(customDimensions.Stage)
| summarize FailureCount = count() by Stage
| order by FailureCount desc
```

**LLM Token Usage**:
```kusto
dependencies
| where name contains "OpenAI"
| extend Tokens = toint(customDimensions.TotalTokens)
| summarize sum(Tokens), avg(duration) by bin(timestamp, 1h)
```

---

## References

- [Codebase Overview](03_Codebase_Overview.md) - Detailed service and model descriptions
- [API Documentation](04_API_Documentation.md) - REST API endpoint details
- [Architecture Overview](../../04_Solution_Architecture/00_Architecture_Overview.md) - System-level architecture
- [Developer Onboarding](../09_Developer_Onboarding.md) - Development setup
- [Durable Functions Patterns](https://learn.microsoft.com/en-us/azure/azure-functions/durable/durable-functions-overview)
- [Semantic Kernel Documentation](https://learn.microsoft.com/en-us/semantic-kernel/)
