---
title: "Quoting Agent - Codebase Overview"
owner: "Crowe AI Team"
last_updated: "2025-10-07"
classification: "Internal - Confidential"
tags: ["quoting-agent", "codebase", "architecture", "durable-functions", "semantic-kernel"]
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
        - "/src/DCIQuotingAgent.FunctionApp/Program.cs"
        - "/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs"
        - "/src/DCIQuotingAgent.FunctionApp/Activities/*.cs"
        - "/src/DCIQuotingAgent.FunctionApp/Triggers/*.cs"
        - "/src/DCIQuotingAgent.AI/Services/*.cs"
        - "/src/DCIQuotingAgent.AI/Skills/*.cs"
        - "/src/DCIQuotingAgent.Data/Services/*.cs"
        - "/src/DCIQuotingAgent.Data/Entities/*.cs"
---

# Quoting Agent - Codebase Overview

> **Note:** This documentation is generated from source references.
> Do not edit or commit code changes here.
> For implementation changes, modify the code repository directly.

## Purpose

This document provides a comprehensive technical overview of the DCI Quoting Agent codebase, detailing the services, data models, orchestration workflow, and data flow within the system. The Quoting Agent automates the extraction of door and frame specifications from RFQ (Request for Quote) PDFs and applies complex pricing logic.

## Context

The Quoting Agent is an Azure Functions-based serverless application built on the **Durable Functions** framework. It leverages **Semantic Kernel** for AI-powered document extraction and implements sophisticated pricing algorithms for door and frame manufacturing quotes.

---

## System Architecture

### Technology Stack

- **Runtime**: .NET 8 (Azure Functions Isolated Worker)
- **Orchestration**: Azure Durable Functions (Task orchestration pattern)
- **AI Framework**: Microsoft Semantic Kernel 1.x
- **LLM**: Azure OpenAI (GPT-4, GPT-4-vision)
- **Database**: Azure SQL Database (EF Core Code-First)
- **Storage**: Azure Blob Storage (document storage, Durable Functions state)
- **Observability**: Application Insights
- **CI/CD**: Azure DevOps Pipelines
- **Containerization**: Docker (multi-stage builds)

### Core Architectural Patterns

1. **Durable Functions Orchestration Pattern**: Long-running workflows with reliable state management
2. **Activity-Based Decomposition**: Each processing step is an isolated, stateless activity
3. **Semantic Kernel Plugin Architecture**: AI skills as composable plugins
4. **Repository Pattern**: Data access abstraction via EF Core
5. **Dependency Injection**: All services use constructor-based DI
6. **Event-Driven Triggers**: Blob storage events, HTTP triggers, Event Grid integration

---

## Project Structure

### Solution Layout

```
DCIQuotingAgent.sln
├── src/
│   ├── DCIQuotingAgent.FunctionApp/    # Azure Functions host (orchestrator)
│   ├── DCIQuotingAgent.AI/             # Semantic Kernel + LLM logic
│   ├── DCIQuotingAgent.Data/           # EF Core + Pricing logic
│   └── DCIQuotingAgent.Shared/         # DTOs and shared models
└── tests/
    └── DCIQuotingAgent.Data.Tests/     # xUnit pricing tests
```

### Dependency Graph

```
FunctionApp → AI → Shared
      │
      └→ Data → Shared
```

**DCIQuotingAgent.FunctionApp** (`src/DCIQuotingAgent.FunctionApp/`)
- Durable Functions orchestrator and activities
- HTTP/Blob/Event Grid triggers
- Dependency injection configuration
- Observability setup (Application Insights)

**DCIQuotingAgent.AI** (`src/DCIQuotingAgent.AI/`)
- Semantic Kernel configuration
- AI plugins/skills for extraction
- Prompt templates (.prompty files)
- Quote extraction orchestration

**DCIQuotingAgent.Data** (`src/DCIQuotingAgent.Data/`)
- EF Core `QuoteDbContext`
- Entity models (Quote, QuoteLine, QuoteLineAttribute, etc.)
- Pricing logic services
- Add-on catalog and code builders

**DCIQuotingAgent.Shared** (`src/DCIQuotingAgent.Shared/`)
- DTOs for inter-layer communication
- Page type enums and models
- No external dependencies (pure POCO)

---

## Durable Functions Architecture

### Orchestration: QuoteProcessingOrchestration

**File**: `src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs`

**Purpose**: Coordinates the multi-step quote processing workflow with reliable state management and error handling.

**Workflow Stages**:

```
1. starting
   ↓
2. download-and-process-file (Activity: ProcessFile)
   ↓
3. data-extraction (Activity: RouteForDataExtraction)
   ↓
4. vetting (Activity: Vetting)
   ↓
5. persist-to-sql (Activity: PersistData)
   ↓
6. price-quote (Activity: PriceQuote)
   ↓
7. completed | completed-with-missing-fields | not-supported
```

**Key Features**:
- **Replay-safe logging**: Uses `context.CreateReplaySafeLogger()` to avoid duplicate logs
- **Custom status tracking**: Each stage updates `context.SetCustomStatus()` for monitoring
- **Error isolation**: Try-catch per activity with detailed failure status
- **Conditional branching**: Handles "NotSupported" and "MoreInfoRequired" cases
- **Quote ID propagation**: Tracks quote ID through all stages for traceability

**Code Reference**: `QuoteProcessingOrchestration.cs:16-172`

### Activities

Activities are stateless, idempotent functions called by the orchestrator.

#### **ProcessFile** (`Activities/ProcessFile.cs`)

**Purpose**: Downloads blob from Azure Storage and extracts text content

**Inputs**: `QuoteEventInfo` (blob URL, file name, quote ID, customer ID)

**Outputs**: `FileProcessingResult` (extracted text, page count, quote ID)

**Process**:
1. Parse blob URL
2. Download PDF using `BlobClient`
3. Extract text via `PdfTextLoader` service
4. Return structured result

#### **RouteForDataExtraction** (`Activities/RouteForExtraction.cs`)

**Purpose**: Orchestrates AI-powered data extraction using Semantic Kernel

**Inputs**: `FileProcessingResult`

**Outputs**: `DataExtractionResult` (extracted quote lines with attributes)

**Process**:
1. Call `QuoteExtractionService.ExtractQuoteLinesAsync()`
2. Semantic Kernel orchestrates extraction skills
3. Classify pages (door vs. frame)
4. Extract structured fields per page type
5. Detect paired doors
6. Extract add-ons
7. Return typed line models

**AI Skills Used**:
- `LineAnalyzerSkill` - Identifies individual lines in text
- `PairDoorDetectionSkill` - Detects paired door configurations
- `FieldExtractionSkill` - Extracts structured fields (JSON)
- `AddOnExtractionSkill` - Identifies hardware add-ons

**Code Reference**: `RouteForExtraction.cs`, `QuoteExtractionService.cs`

#### **Vetting** (`Activities/Vetting.cs`)

**Purpose**: Validates extracted data against business rules

**Inputs**: `DataExtractionResult`

**Outputs**: `VettingResult` (success/failure, validation messages per line)

**Validation Rules** (implemented but currently pass-through):
- Dimensional constraints
- Material compatibility
- Required field presence
- Cross-line consistency

**Status**: Currently returns success for all lines; validation logic is a placeholder for future enhancement.

**Code Reference**: `Vetting.cs:10-30`

#### **PersistData** (`Activities/PersistData.cs`)

**Purpose**: Saves extracted quote data to Azure SQL Database

**Inputs**: `DataExtractionResult`

**Outputs**: `PersistenceResult` (quote ID, version ID, line count)

**Process**:
1. Resolve or create `Quote` entity
2. Create `QuoteVersion` for this extraction
3. For each extracted line:
   - Create `QuoteLine` with DCILineNumber
   - Create `QuoteLineAttribute` rows for each field
   - Store raw extracted text in `RawText`
4. Save via `QuoteDbContext.SaveChangesAsync()`
5. Update quote status to "Extracted"

**Entity Relationships**:
```
Quote (1) ←→ (N) QuoteVersion (1) ←→ (N) QuoteLine (1) ←→ (N) QuoteLineAttribute
```

**Code Reference**: `PersistData.cs:15-80`

#### **PriceQuote** (`Activities/PriceQuote.cs`)

**Purpose**: Calculates prices for all quote lines using complex pricing logic

**Inputs**: `DataExtractionResult`

**Outputs**: `PricingResult` (total price, line prices, rule adjustments)

**Process**:
1. Load quote lines from database
2. For each line:
   - Call `PricingLogic.CalculatePriceAsync(quoteLineId)`
   - Build item code via `BaseItemCodeBuilder`
   - Lookup base price from `ItemPrice` table
   - Apply add-on pricing via `DoorAddOnCodeBuilder` / `FrameAddOnCodeBuilder`
   - Calculate rule-based adjustments (quantity discounts, special configurations)
3. Store prices in `QuoteLinePrice` table
4. Update `QuoteLine.TotalPrice` and `QuoteLine.FinalPrice`
5. Update quote status to "Priced" or "MoreInfoRequired"

**Pricing Components**:
- Base item price (from catalog)
- Add-on prices (cutouts, vision lites, bumpers, etc.)
- Rule adjustments (tiered pricing, special configurations)

**Code Reference**: `PriceQuote.cs:18-70`, `PricingLogic.cs`

---

## Triggers

### EventGridQuoteStarter (`Triggers/EventGridQuoteStarter.cs`)

**Purpose**: Auto-start orchestration when PDF is uploaded to Blob Storage

**Trigger**: Event Grid `Microsoft.Storage.BlobCreated` event

**Process**:
1. Parse blob created event
2. Extract quote ID and customer ID from filename pattern: `{QUOTEID}-{CUSTOMERID}.pdf`
3. Construct `QuoteEventInfo`
4. Start `QuoteProcessingOrchestration` via `DurableTaskClient`

**Code Reference**: `EventGridQuoteStarter.cs:12-50`

### QuoteProcessingOrchestration_HttpStart (`Orchestrations/QuoteProcessingOrchestration.cs:174-211`)

**Purpose**: Manually start orchestration via HTTP POST

**Endpoint**: `POST /api/QuoteProcessingOrchestration_HttpStart`

**Request Body**:
```json
{
  "blobUrl": "https://storage.blob.core.windows.net/quotes/12345-67890.pdf",
  "fileName": "12345-67890.pdf",
  "quoteId": "12345",
  "customerId": "67890",
  "metadata": {}
}
```

**Response**: 202 Accepted with orchestration management URLs (statusQueryGetUri, etc.)

### AddOnAttributes (`Triggers/AddOnAttributes.cs`)

**Purpose**: HTTP API for managing add-on attributes on quote lines

**Endpoints**:
- `POST /api/quotes/{quoteId}/lines/{quoteLineId}/addons` - Create add-on
- `GET /api/quotes/{quoteId}/lines/{quoteLineId}/addons` - List add-ons
- `GET /api/quotes/{quoteId}/lines/{quoteLineId}/addons/{attributeId}` - Get add-on
- `PUT /api/quotes/{quoteId}/lines/{quoteLineId}/addons/{attributeId}` - Update add-on
- `DELETE /api/quotes/{quoteId}/lines/{quoteLineId}/addons/{attributeId}` - Delete add-on
- `POST /api/quotes/{quoteId}/lines/{quoteLineId}/addons/batch` - Batch create
- `DELETE /api/quotes/{quoteId}/lines/{quoteLineId}/addons/batch` - Batch delete

**Add-On Structure**:
- Primary attribute: `AttrName = "AddOn"`, `AttrValue = "VisionLite"`
- Companion attributes: `AddOn_Quantity`, `AddOn_Height`, `AddOn_Width`
- All share same `AddOnID` for grouping

**Code Reference**: `AddOnAttributes.cs:18-250`

### Other HTTP Triggers

**CreateBlankQuoteLine** (`Triggers/CreateBlankQuoteLine.cs`)
- `POST /api/quotes/{quoteId}/lines` - Manually create blank line

**DeleteQuoteLine** (`Triggers/DeleteQuoteLine.cs`)
- `DELETE /api/quotes/{quoteId}/lines/{quoteLineId}` - Delete line

**RecalculateQuote** (`Triggers/RecalculateQuote.cs`)
- `POST /api/quotes/{quoteId}/recalculate` - Re-run pricing after manual edits

**BatchAttributeEdit** (`Triggers/BatchAttributeEdit.cs`)
- `POST /api/quotes/{quoteId}/lines/{quoteLineId}/attributes/batch` - Bulk update attributes

**BatchLineDelete** (`Triggers/BatchLineDelete.cs`)
- `DELETE /api/quotes/{quoteId}/lines/batch` - Delete multiple lines

---

## AI Services (Semantic Kernel)

### QuoteExtractionService (`AI/Services/QuoteExtractionService.cs`)

**Purpose**: High-level orchestration of AI-powered extraction

**Key Method**: `ExtractQuoteLinesAsync(string documentText, int quoteId, int customerId)`

**Process**:
1. Initialize Semantic Kernel with registered plugins
2. Call `ExtractionOrchestrator` skill to coordinate extraction
3. Parse LLM responses into typed models
4. Return `List<ExtractedQuoteLine>`

**Dependencies**:
- `IKernel` (Semantic Kernel instance)
- All extraction skills (registered as plugins)

**Code Reference**: `QuoteExtractionService.cs:25-120`

### Semantic Kernel Skills

#### **ExtractionOrchestrator** (`AI/Skills/ExtractionOrchestrator.cs`)

**Purpose**: Orchestrates the multi-step extraction pipeline

**Steps**:
1. Line identification (via `LineAnalyzerSkill`)
2. Page classification (door vs. frame)
3. Field extraction per page type
4. Pair door detection
5. Add-on extraction

**Prompting Strategy**: Uses multi-shot prompting with examples

**Code Reference**: `ExtractionOrchestrator.cs`

#### **LineAnalyzerSkill** (`AI/Skills/LineAnalyzerSkill.cs`)

**Purpose**: Identifies individual quote lines in raw PDF text

**Input**: Raw document text

**Output**: Array of line texts

**Method**: LLM-based segmentation using structural cues (line numbers, spacing, etc.)

#### **FieldExtractionSkill** (`AI/Skills/FieldExtractionSkill.cs`)

**Purpose**: Extracts structured fields from line text

**Variants**:
- **FieldExtractionSkill** - Original implementation
- **FieldExtractionSkillJSON** - JSON schema-based extraction (preferred)

**Input**: Line text, page type (door/frame)

**Output**: JSON object with typed fields

**Supported Page Types**:
- SingleDoor, PairDoor, DutchDoor
- LeadLinedDoor, BulletResistantDoor, STCDoor
- ThreeSideFrame, FourSideFrame, BorrowedLiteFrame, PocketFrame, FlushFrame
- Frame variants (with sidelight, transom, etc.)

**Prompt Templates**: `.prompty` files in `AI/Prompts/`

**Code Reference**: `FieldExtractionSkillJSON.cs:18-90`

#### **PairDoorDetectionSkill** (`AI/Skills/PairDoorDetectionSkill.cs`)

**Purpose**: Detects paired door configurations

**Logic**:
- Analyzes door width and configuration attributes
- Detects "Pair", "2-Door", or double-width indicators
- Marks doors as paired for pricing purposes

**Code Reference**: `PairDoorDetectionSkill.cs:15-60`

#### **AddOnExtractionSkill** (`AI/Skills/AddOnExtractionSkill.cs`)

**Purpose**: Extracts hardware add-ons from line text

**Detected Add-Ons**:
- Vision lites
- Louvers
- Bumpers
- Custom cutouts
- Weatherstripping
- Hardware upgrades

**Output**: List of add-on names with optional dimensions

**Code Reference**: `AddOnExtractionSkill.cs:12-70`

---

## Data Layer

### Entity Models

#### **Quote** (`Data/Entities/Quote.cs:4-14`)

```csharp
public class Quote
{
    public int QuoteID { get; set; }
    public string? CreatedBy { get; set; }
    public DateTime? CreatedOn { get; set; }
    public int CustomerID { get; set; }
    public int DWQuoteID { get; set; }
    public int? RevisionNumber { get; set; }
    public string? ClaimedBy { get; set; }
    public ICollection<QuoteVersion> Versions { get; set; }
}
```

#### **QuoteVersion** (`Data/Entities/QuoteVersion.cs`)

**Purpose**: Represents a specific version/revision of a quote

**Key Fields**:
- `QuoteVersionID` (PK)
- `QuoteID` (FK)
- `VersionNumber` (int)
- `Status` (string) - "Pending", "Extracted", "Priced", "MoreInfoRequired", "NotSupported"
- `BlobUrl` (string) - Source PDF URL
- `CreatedOn` (DateTime)

**Relationships**:
- Belongs to one `Quote`
- Has many `QuoteLine`

#### **QuoteLine** (`Data/Entities/QuoteLine.cs:4-18`)

```csharp
public class QuoteLine
{
    public int QuoteLineID { get; set; }
    public int QuoteVersionID { get; set; }
    public int DCILineNumber { get; set; }
    public string RawText { get; set; }
    public int Quantity { get; set; }
    public decimal? TotalPrice { get; set; }
    public decimal? FinalPrice { get; set; }
    public string? LineType { get; set; }  // "Door", "Frame"
    public bool IsStick { get; set; }
    public string? VettingResults { get; set; }

    public QuoteVersion? QuoteVersion { get; set; }
    public ICollection<QuoteLineAttribute> Attributes { get; set; }
    public ICollection<QuoteLinePrice> Prices { get; set; }
}
```

#### **QuoteLineAttribute** (`Data/Entities/QuoteLineAttribute.cs`)

**Purpose**: Stores extracted field values as key-value pairs

**Key Fields**:
- `QuoteLineAttributeID` (PK)
- `QuoteLineID` (FK)
- `AttrName` (string) - e.g., "Width", "Height", "Material", "AddOn"
- `AttrValue` (string) - extracted value
- `AddOnID` (int?) - Groups related add-on attributes

**Examples**:
```
AttrName: "Width", AttrValue: "3'-0\""
AttrName: "Height", AttrValue: "7'-0\""
AttrName: "AddOn", AttrValue: "VisionLite", AddOnID: 1
AttrName: "AddOn_Quantity", AttrValue: "2", AddOnID: 1
```

#### **QuoteLinePrice** (`Data/Entities/QuoteLinePrice.cs`)

**Purpose**: Stores pricing breakdown per line

**Key Fields**:
- `QuoteLinePriceID` (PK)
- `QuoteLineID` (FK)
- `ComponentType` (string) - "BaseItem", "AddOn", "RuleAdjustment"
- `ItemCode` (string) - Generated item code
- `Description` (string)
- `Quantity` (int)
- `UnitPrice` (decimal)
- `TotalPrice` (decimal)

#### **ItemPrice** (`Data/Entities/ItemPrice.cs`)

**Purpose**: Master pricing catalog for base items

**Key Fields**:
- `ItemPriceID` (PK)
- `ItemCode` (string, unique) - e.g., "D-WD-34-80-175"
- `BasePrice` (decimal)
- `EffectiveDate` (DateTime)
- `Category` (string) - "Door", "Frame", "Hardware"

---

### Services

#### **PricingLogic** (`Data/Services/PricingLogic.cs`)

**Purpose**: Executes complex pricing calculations

**Key Method**: `CalculatePriceAsync(int quoteLineId)`

**Steps**:
1. Load `QuoteLine` with attributes
2. Build item code via `BaseItemCodeBuilder`
3. Lookup base price from `ItemPrice` table
4. Calculate add-on prices via `DoorAddOnCodeBuilder` or `FrameAddOnCodeBuilder`
5. Apply rule-based adjustments
6. Create `QuoteLinePrice` records
7. Update `QuoteLine.TotalPrice` and `FinalPrice`

**Pricing Rules**:
- Quantity tiering (discounts for bulk orders)
- Material surcharges (stainless steel, exotic woods)
- Size-based pricing (oversize doors)
- Configuration complexity (bullet-resistant, lead-lined)

**Code Reference**: `PricingLogic.cs:30-200`

#### **BaseItemCodeBuilder** (`Data/Services/BaseItemCodeBuilder.cs`)

**Purpose**: Generates standardized item codes from attributes

**Format**: `{Category}-{Material}-{Width}-{Height}-{Thickness}`

**Example**: `D-WD-36-84-175` (Door, Wood, 36" wide, 84" tall, 1.75" thick)

**Code Reference**: `BaseItemCodeBuilder.cs:15-100`

#### **DoorAddOnCodeBuilder** (`Data/Services/AddOns/DoorAddOnCodeBuilder.cs`)

**Purpose**: Generates item codes for door add-ons

**Supported Add-Ons** (from `DoorAddOnCatalog.cs`):
- Vision lites (various sizes)
- Louvers
- Bumpers
- Cutouts (custom dimensions)
- Hardware upgrades

**Pricing Strategy**:
- Fixed price add-ons (bumper = $25)
- Dimension-based add-ons (vision lite = $50 + $5/sq ft)
- Tiered pricing (cutout tiers based on size)

**Code Reference**: `DoorAddOnCodeBuilder.cs:20-150`

#### **FrameAddOnCodeBuilder** (`Data/Services/AddOns/FrameAddOnCodeBuilder.cs`)

**Purpose**: Generates item codes for frame add-ons

**Supported Add-Ons**:
- Sidelights
- Transoms
- Borrowed lites
- Reinforcements

**Code Reference**: `FrameAddOnCodeBuilder.cs:18-120`

#### **QuoteLineService** (`Data/Services/QuoteLineService.cs`)

**Purpose**: Business logic for quote line CRUD operations

**Key Methods**:
- `CreateBlankLineAsync(quoteId)` - Creates empty line for manual entry
- `DeleteLineAsync(quoteLineId)` - Soft delete line
- `UpdateAttributesAsync(quoteLineId, attributes)` - Batch update attributes

**Code Reference**: `QuoteLineService.cs:15-80`

---

## Configuration and Startup

### Program.cs (`FunctionApp/Program.cs:12-41`)

**Key Registrations**:

1. **Durable Functions**:
   ```csharp
   builder.ConfigureFunctionsWebApplication();
   ```

2. **Application Insights**:
   ```csharp
   builder.Services.AddApplicationInsightsTelemetryWorkerService();
   builder.Services.ConfigureFunctionsApplicationInsights();
   builder.Services.AddSingleton<ITelemetryInitializer, CloudRoleNameInitializer>();
   ```

3. **AI Services** (via extension method):
   ```csharp
   builder.Services.AddQuoteExtractionAI(builder.Configuration);
   ```
   - Registers Semantic Kernel
   - Registers all skills as plugins
   - Configures Azure OpenAI client

4. **Data Access** (via extension method):
   ```csharp
   builder.Services.AddQuoteDataAccess(builder.Configuration);
   ```
   - Registers `QuoteDbContext` with SQL Server
   - Registers `PricingLogic`, `BaseItemCodeBuilder`, etc.
   - Optionally runs `EnsureCreated()` if `ENSURE_DB=true`

**Environment Variables**:
- `AzureWebJobsStorage` - Blob storage connection (also used for Durable Functions state)
- `OPENAI_API_KEY` - Azure OpenAI key
- `OPENAI_API_ENDPOINT` - Azure OpenAI endpoint
- `SQLCONNSTR_DefaultConnection` - SQL connection string
- `APPLICATIONINSIGHTS_CONNECTION_STRING` - App Insights connection
- `ENSURE_DB` - Set to "true" to auto-create database on startup (dev only)

---

## Data Flow

### End-to-End Processing Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│ 1. Blob Upload to Azure Storage                                     │
│    - PDF dropped into 'quotes' container                            │
│    - Filename format: {QUOTEID}-{CUSTOMERID}.pdf                    │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 2. Event Grid Trigger (EventGridQuoteStarter)                       │
│    - Parses blob created event                                      │
│    - Extracts quote ID and customer ID from filename                │
│    - Starts QuoteProcessingOrchestration                            │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 3. Durable Orchestration: QuoteProcessingOrchestration              │
│    Status: "starting"                                                │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 4. Activity: ProcessFile                                             │
│    Status: "download-and-process-file"                               │
│    - Download blob from storage                                      │
│    - Extract text via PDF parser                                     │
│    - Return FileProcessingResult                                     │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 5. Activity: RouteForDataExtraction                                  │
│    Status: "data-extraction"                                         │
│    a) QuoteExtractionService.ExtractQuoteLinesAsync()               │
│       - Initialize Semantic Kernel                                   │
│    b) ExtractionOrchestrator orchestrates:                          │
│       - LineAnalyzerSkill: Identify lines                           │
│       - FieldExtractionSkillJSON: Extract fields per line           │
│       - PairDoorDetectionSkill: Detect paired doors                 │
│       - AddOnExtractionSkill: Extract add-ons                       │
│    c) Return DataExtractionResult with typed line models            │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 6. Activity: Vetting                                                 │
│    Status: "vetting"                                                 │
│    - Validate extracted data (currently pass-through)               │
│    - Return VettingResult                                            │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 7. Activity: PersistData                                             │
│    Status: "persist-to-sql"                                          │
│    - Create/resolve Quote entity                                     │
│    - Create QuoteVersion                                             │
│    - Create QuoteLine for each extracted line                       │
│    - Create QuoteLineAttribute for each field                       │
│    - Save to QuoteDbContext                                          │
│    - Update QuoteVersion.Status = "Extracted"                       │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 8. Activity: PriceQuote                                              │
│    Status: "price-quote"                                             │
│    For each QuoteLine:                                               │
│      a) PricingLogic.CalculatePriceAsync(quoteLineId)               │
│      b) BaseItemCodeBuilder: Generate item code                     │
│      c) Lookup base price from ItemPrice table                      │
│      d) DoorAddOnCodeBuilder / FrameAddOnCodeBuilder:               │
│         Calculate add-on prices                                      │
│      e) Apply rule adjustments (quantity, material, size)           │
│      f) Create QuoteLinePrice records                               │
│      g) Update QuoteLine.TotalPrice and FinalPrice                  │
│    Update QuoteVersion.Status = "Priced"                            │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 9. Orchestration Complete                                            │
│    Status: "completed" | "completed-with-missing-fields"            │
│    Return PersistenceResult                                          │
└─────────────────────────────────────────────────────────────────────┘
```

### Error Handling Flow

```
Error at Any Stage
    │
    ▼
Log Error with Application Insights
    │
    ▼
Set CustomStatus to "{stage}:failed"
    │
    ▼
Throw exception (orchestration terminates)
    │
    ▼
Durable Functions records failure state
    │
    ▼
Client can query statusQueryGetUri for error details
```

**Recovery**: Re-running orchestration with same input will restart from beginning (idempotent activities)

---

## Testing

### Unit Tests (`tests/DCIQuotingAgent.Data.Tests/`)

**Framework**: xUnit + EF Core InMemory

**Test Categories** (via `Trait` attribute):
- `pricing` - Pricing logic tests
- `itemcode` - Item code builder tests
- `addon` - Add-on catalog tests

**Run Pricing Tests Only**:
```bash
dotnet test --filter "category=pricing"
```

**Key Test Files**:
- `PricingLogicTests.cs` - Core pricing algorithm tests
- `PricingLogic_RealDataTests.cs` - Tests with production-like data
- `PricingScenariosTests.cs` - End-to-end pricing scenarios
- `BaseItemCodeBuilderTests.cs` - Item code generation tests

**Code Reference**: `tests/DCIQuotingAgent.Data.Tests/`

---

## Deployment

### Docker Configuration

**Dockerfile** (Multi-stage build):
```dockerfile
# Stage 1: Build
FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
COPY . /src
WORKDIR /src
RUN dotnet publish src/DCIQuotingAgent.FunctionApp/DCIQuotingAgent.FunctionApp.csproj \
    -c Release -o /app/publish

# Stage 2: Runtime
FROM mcr.microsoft.com/azure-functions/dotnet-isolated:4-dotnet-isolated8.0
COPY --from=build /app/publish /home/site/wwwroot
```

### Azure Container Apps Deployment

**CI/CD Pipelines**:
- `deployment/azure-pipelines.yml` - Main deployment pipeline
- `deployment/dev-pipeline.yml` - Dev environment pipeline
- `deployment/pr-validation.yml` - PR validation pipeline

**Pipeline Stages**:
1. **Build**: Compile, test, build Docker image
2. **Push**: Push to Azure Container Registry
3. **Deploy**: Update Azure Container App with new image

**Environment Variables (Required)**:
- `AzureWebJobsStorage` - Storage account connection string
- `OPENAI_API_KEY` - Azure OpenAI key
- `OPENAI_API_ENDPOINT` - Azure OpenAI endpoint URL
- `SQLCONNSTR_DefaultConnection` - SQL Server connection string
- `APPLICATIONINSIGHTS_CONNECTION_STRING` - App Insights connection string

---

## Key Design Decisions

### 1. Durable Functions for Orchestration

**Rationale**: Document processing is long-running (30-90 seconds). Durable Functions provides:
- Reliable state management across async operations
- Automatic checkpointing and replay
- Horizontal scaling without request timeouts
- Built-in monitoring via status queries

**Trade-off**: Increased complexity vs. simple Azure Functions

### 2. Semantic Kernel for AI Orchestration

**Rationale**: Semantic Kernel offers:
- Plugin-based architecture for composable AI skills
- Prompt template management
- Built-in retry and error handling for LLM calls
- Extensibility for future AI enhancements

**Alternative Considered**: Direct Azure OpenAI SDK calls (rejected for lack of orchestration features)

### 3. EAV Pattern for Attributes

**Rationale**: `QuoteLineAttribute` uses Entity-Attribute-Value pattern:
- Flexible schema for diverse door/frame types
- Easy to add new attribute types without schema changes
- Supports add-ons with grouped attributes (via `AddOnID`)

**Trade-off**: Query performance vs. schema flexibility

### 4. Separate Pricing Activity

**Rationale**: Pricing is computationally expensive and may fail independently:
- Decouples extraction from pricing for better error isolation
- Allows re-pricing without re-extraction
- Supports manual edits before pricing

### 5. JSON-Based Field Extraction

**Rationale**: `FieldExtractionSkillJSON` uses JSON schema:
- Structured, typed output from LLM
- Easier to validate and parse
- Reduces post-processing complexity

**Alternative**: Free-form text parsing (rejected for reliability issues)

---

## Performance Characteristics

### Typical Processing Times (Per Quote)

- **PDF Download**: 1-2 seconds
- **Text Extraction**: 2-5 seconds
- **AI Extraction** (per line): 3-8 seconds (LLM calls)
- **Vetting**: 0.1-0.5 seconds
- **Persistence**: 1-2 seconds (database writes)
- **Pricing** (per line): 0.5-1 second
- **Total**: 30-90 seconds for 5-10 line quote

### Scalability Considerations

- **Bottleneck**: Azure OpenAI API rate limits (Tokens Per Minute)
- **Mitigation**: Durable Functions queues orchestrations; horizontal scaling adds workers
- **Database**: Connection pooling; indexed queries on QuoteID, QuoteVersionID, QuoteLineID
- **Storage**: Blob storage scales automatically

---

## Maintenance Notes

### Common Troubleshooting

**Symptom**: Orchestration stuck in "data-extraction"
**Cause**: Azure OpenAI API timeout or rate limit
**Resolution**: Check App Insights for LLM errors, increase TPM quota

**Symptom**: Pricing returns $0
**Cause**: Item code not found in `ItemPrice` table
**Resolution**: Check item code generation logic, verify pricing catalog is populated

**Symptom**: Add-ons not detected
**Cause**: LLM prompt needs tuning for specific terminology
**Resolution**: Update prompt templates in `AI/Prompts/`, retrain with examples

### Adding New Door/Frame Types

1. Add page type enum to `Shared/Models/PageTypes.cs`
2. Create page model in `Shared/Models/DoorPages.cs` or `FramePages.cs`
3. Create prompt template in `AI/Prompts/{PageType}.prompty`
4. Update `FieldExtractionSkillJSON` to handle new page type
5. Update `BaseItemCodeBuilder` to generate item code for new type
6. Add pricing rules to `PricingLogic` if needed
7. Add unit tests to `tests/DCIQuotingAgent.Data.Tests/`

---

## References

- [API Documentation](04_API_Documentation.md)
- [Process Flow Diagram](06_Process_Flow.md)
- [Architecture Overview](../../04_Solution_Architecture/00_Architecture_Overview.md)
- [Developer Onboarding](../09_Developer_Onboarding.md)
- [Semantic Kernel Documentation](https://learn.microsoft.com/en-us/semantic-kernel/)
- [Durable Functions Documentation](https://learn.microsoft.com/en-us/azure/azure-functions/durable/)
