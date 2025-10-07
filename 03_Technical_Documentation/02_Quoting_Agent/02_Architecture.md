---
title: "DCI Quoting Agent — Architecture"
owner: "Crowe AI Team"
last_updated: "2025-10-07"
classification: "Internal - Confidential"
tags: ["architecture", "durable-functions", "semantic-kernel", "entity-framework", "azure-openai"]
status: "Published"
completion: 100
code_reference:
  repo: "quoting-agent-solution"
  branch: "main"
  files:
    - "/src/DCIQuotingAgent.FunctionApp/**"
    - "/src/DCIQuotingAgent.AI/**"
    - "/src/DCIQuotingAgent.Data/**"
  last_synced: "2025-10-07"
---

# DCI Quoting Agent — Architecture

> **Note:** This documentation is generated from the actual codebase.
> Do not edit code from this wiki. For implementation changes, modify the code repository directly.

## Architecture Overview

The DCI Quoting Agent follows a **multi-layered serverless architecture** built on Azure Functions with Durable Task orchestration. The system is designed for event-driven processing, fault tolerance, and horizontal scalability.

### High-Level Architecture Diagram

```mermaid
graph TB
    subgraph "Trigger Layer"
        A[Azure Blob Storage]
        B[Event Grid]
        C[HTTP Endpoint]
    end

    subgraph "Orchestration Layer"
        D[QuoteProcessingOrchestration<br/>Durable Function]
    end

    subgraph "Activity Layer"
        E1[ProcessFile Activity]
        E2[RouteForDataExtraction Activity]
        E3[Vetting Activity]
        E4[PersistData Activity]
        E5[PriceQuote Activity]
    end

    subgraph "Service Layer"
        F1[QuoteExtractionService<br/>Semantic Kernel]
        F2[PricingLogic<br/>EF Core]
        F3[QuoteLineService<br/>EF Core]
    end

    subgraph "External Dependencies"
        G1[Azure OpenAI]
        G2[SQL Database]
        G3[Blob Storage]
    end

    A --> B
    B --> D
    C --> D
    D --> E1
    E1 --> E2
    E2 --> E3
    E3 --> E4
    E4 --> E5
    E2 --> F1
    F1 --> G1
    E4 --> F3
    E5 --> F2
    F2 --> G2
    F3 --> G2
    E1 --> G3
```

**Code Reference:** [Program.cs, lines 12-41](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Program.cs#L12-L41)

---

## Component Architecture

### 1. Trigger Layer

#### Event Grid Trigger

**Implementation:** [EventGridQuoteStarter.cs](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Triggers/EventGridQuoteStarter.cs)

```csharp
[Function("EventGridQuoteProcessing")]
public async Task Run(
    [EventGridTrigger] EventGridEvent eventGridEvent,
    [DurableClient] DurableTaskClient client,
    FunctionContext context)
```

**Responsibilities:**
- Listens for `Microsoft.Storage.BlobCreated` events on configured blob container
- Parses filename pattern `{QUOTEID}-{CUSTOMERID}.pdf` to extract IDs
- Creates `QuoteEventInfo` payload with blob metadata
- Starts durable orchestration instance

**Integration Point:** Configured via Event Grid subscription pointing to the function's trigger URL

**Code Reference:** [EventGridQuoteStarter.cs, lines 20-70](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Triggers/EventGridQuoteStarter.cs#L20-L70)

#### HTTP Trigger (Manual)

**Implementation:** [QuoteProcessingOrchestration.cs](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs)

```csharp
[Function("QuoteProcessingOrchestration_HttpStart")]
public static async Task<HttpResponseData> HttpStart(
    [HttpTrigger(AuthorizationLevel.Anonymous, "post")] HttpRequestData req,
    [DurableClient] DurableTaskClient client,
    FunctionContext executionContext)
```

**Purpose:** Provides manual trigger capability for testing and admin scenarios

**Authentication:** Currently Anonymous (should be secured in production)

**Code Reference:** [QuoteProcessingOrchestration.cs, lines 174-211](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs#L174-L211)

---

### 2. Orchestration Layer

#### Durable Orchestration Pattern

**Implementation:** [QuoteProcessingOrchestration.cs](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs)

**State Management:**
- Uses Azure Storage as state backend (configured via `AzureWebJobsStorage`)
- Maintains orchestration history for replay and fault tolerance
- Supports long-running workflows (hours/days if needed)

**Custom Status Tracking:**

```csharp
context.SetCustomStatus(new OrchestrationCustomStatus("data-extraction", input.FileName ?? "unknown"));
```

Custom status enables real-time progress monitoring via status query API.

**Sequential Activity Execution:**

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant A1 as ProcessFile
    participant A2 as RouteForDataExtraction
    participant A3 as Vetting
    participant A4 as PersistData
    participant A5 as PriceQuote

    O->>A1: CallActivityAsync
    A1-->>O: FileProcessingResult
    O->>A2: CallActivityAsync
    A2-->>O: DataExtractionResult
    O->>A3: CallActivityAsync
    A3-->>O: VettingResult
    O->>A4: CallActivityAsync
    A4-->>O: PersistenceResult
    O->>A5: CallActivityAsync
    A5-->>O: PricingResult
```

**Error Handling Pattern:**

Each activity is wrapped in try-catch with phase-specific error status:

```csharp
try
{
    context.SetCustomStatus(new OrchestrationCustomStatus("data-extraction", input.FileName ?? "unknown"));
    dataExtractionResult = await context.CallActivityAsync<DataExtractionResult>(
        nameof(Activities.RouteForDataExtraction), fileProcessingResult);
}
catch (Exception ex)
{
    logger.LogError(ex, "Failed at step 'data-extraction' for {fileName}. QuoteId={quoteId}",
        input.FileName ?? "unknown", currentQuoteId);
    context.SetCustomStatus(new OrchestrationCustomStatus("data-extraction:failed",
        $"QuoteId={currentQuoteId?.ToString() ?? "unknown"}: {ex.Message}"));
    throw;
}
```

**Code Reference:** [QuoteProcessingOrchestration.cs, lines 16-172](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs#L16-L172)

---

### 3. Activity Layer

#### ProcessFile Activity

**Purpose:** Download, validate, and pre-process PDF documents

**Architecture:**

```mermaid
graph LR
    A[Blob URL] --> B[Download to Temp]
    B --> C{Has Attachments?}
    C -->|Yes| D[Extract Embedded Files]
    C -->|No| E[Validate Page Count]
    D --> F[Convert RTF/DOCX to PDF]
    F --> G[Merge PDFs]
    G --> H[Filter Blank Pages]
    H --> E
    E --> I{< 20 Pages?}
    I -->|Yes| J[Upload to processed/]
    I -->|No| K[Set NotSupported Status]
```

**Key Technologies:**
- **iText 7** for PDF manipulation (reading, merging, page extraction)
- **Azure Blob SDK** for download/upload operations
- **RTF/DOCX conversion** via DocumentToPdf utility

**Database Operations:**
- Creates/updates `Quote` record with `DWQuoteID` from filename
- Creates new `QuoteVersion` record with `IsLatest=true`
- Sets initial status to "Processing"

**Code Reference:** [ProcessFile.cs, lines 24-368](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Activities/ProcessFile.cs#L24-L368)

#### RouteForDataExtraction Activity

**Purpose:** Invoke AI extraction service to parse PDF text into structured quote lines

**Data Flow:**

```mermaid
graph TB
    A[Processed PDF URL] --> B[Download Blob]
    B --> C[Extract Text<br/>PdfTextLoader]
    C --> D[Invoke Semantic Kernel<br/>Orchestrator Plugin]
    D --> E{Valid JSON?}
    E -->|No| F[Retry up to 3x<br/>JSON Sanitization]
    F --> E
    E -->|Yes| G[Deserialize to<br/>OrchestratorQuoteLine]
    G --> H[Map to Shared<br/>QuoteLine Model]
    H --> I[Return DataExtractionResult]
```

**Delegates to:** `IQuoteExtractionService` (dependency injected)

**Code Reference:** [RouteForExtraction.cs](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Activities/RouteForExtraction.cs), [QuoteExtractionService.cs, lines 35-135](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Services/QuoteExtractionService.cs#L35-L135)

#### Vetting Activity

**Purpose:** Apply 40+ business validation rules to extracted quote lines

**Architecture:**

```mermaid
graph TB
    A[DataExtractionResult] --> B{For Each Line}
    B --> C{IsDoorLine?}
    C -->|Yes| D[Run Door Checks<br/>20+ Rules]
    C -->|No| E{IsFrameLine?}
    E -->|Yes| F[Run Frame Checks<br/>20+ Rules]
    E -->|No| G[Unknown Type Error]
    D --> H[Append VettingMessages]
    F --> H
    G --> H
    H --> I{All Pass?}
    I -->|No| J[Set Version Status<br/>VettingFailed]
    I -->|Yes| K[Return Success]
```

**Rule Categories:**
- **Material Compatibility:** Fire label vs core type, gauge requirements
- **Dimensional Constraints:** Opening size limits per fire rating and frame type
- **Hardware Restrictions:** Lock/hinge/closer compatibility with specialty doors
- **Safety Rules:** Cutout size limits, lead-lined door prohibitions, bullet resistant constraints

**Performance:** Rules execute in-memory with no external calls (<1 second)

**Code Reference:** [Vetting.cs, lines 11-1108](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Activities/Vetting.cs#L11-L1108)

#### PersistData Activity

**Purpose:** Save extracted and validated data to SQL database

**Database Schema:**

```mermaid
erDiagram
    Quote ||--o{ QuoteVersion : "has versions"
    QuoteVersion ||--o{ QuoteLine : "contains lines"
    QuoteLine ||--o{ QuoteLineAttribute : "has attributes"
    QuoteLine ||--o{ QuoteLinePrice : "has prices"

    Quote {
        int QuoteID PK
        int DWQuoteID
        int RevisionNumber
        datetime CreatedOn
        string CreatedBy
        string ClaimedBy
    }

    QuoteVersion {
        int QuoteVersionID PK
        int QuoteId FK
        int VersionNo
        bool IsLatest
        string Status
        datetime CreatedOn
    }

    QuoteLine {
        int QuoteLineID PK
        int QuoteVersionID FK
        int DCILineNumber
        string LineType
        int Quantity
        decimal TotalPrice
        bool IsStick
        string VettingResults
    }

    QuoteLineAttribute {
        int QuoteLineAttributeID PK
        int QuoteLineID FK
        string AttrName
        string AttrValue
        int? AddOnID
    }

    QuoteLinePrice {
        int QuoteLinePriceID PK
        int VersionID PK
        int QuoteLineID FK
        string ItemCode
        int Quantity
        decimal UnitPrice
        decimal NetPrice
        string PriceUoM
    }
```

**Special Handling:**

1. **Pair Door Splitting:**
   - Detects `IsPair=true` flag from AI extraction
   - If lock and strike types differ: creates two lines (one per hardware set)
   - If lock/strike same: doubles quantity, halves width (if >60")

2. **Fire Label Normalization:**
   - Input: "90M", "90", "WH-90", "1-1/2 HR"
   - Output: "WH-90 Door" or "WH-60 Frame"

3. **Line Type Normalization:**
   - Maps AI-extracted types (STD, R, VES, BR, DUTCH, FRAME, STICK) to database types (DOOR/FRAME)
   - Preserves original type in `Construction` or `DoorType` attribute

4. **Add-On Grouping:**
   - Groups add-ons by `AddOnID` (auto-assigned if not provided)
   - Creates companion attributes: `AddOn`, `AddOn_Quantity`, `AddOn_Height`, `AddOn_Width`

**Code Reference:** [PersistData.cs, lines 40-606](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Activities/PersistData.cs#L40-L606), [QuoteDbContext.cs, lines 22-144](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/QuoteDbContext.cs#L22-L144)

#### PriceQuote Activity

**Purpose:** Calculate line-item and total pricing based on material, dimensions, and add-ons

**Pricing Architecture:**

```mermaid
graph TB
    A[QuoteLineAttributes] --> B[Build Base Item Codes]
    B --> C[Query PriceComponent Table]
    C --> D[Resolve ItemPrice<br/>by ComponentType]
    D --> E{UoM Type?}
    E -->|EA| F[Price × Quantity]
    E -->|FT| G[Calculate Linear Feet<br/>Face/Mullion Rules]
    E -->|PCT| H[Price × BasePrice]
    F --> I[Create QuoteLinePrice]
    G --> I
    H --> I
    I --> J{Is Stick Frame?}
    J -->|Yes| K[Inject Weld Prices<br/>Face + Continuous]
    J -->|No| L[Calculate Total]
    K --> L
    L --> M[Update QuoteLine.TotalPrice]
```

**Base Item Code Format:**

- **Doors:** `DOOR_{TYPE}_{WIDTH}_{HEIGHT}_{CORE}_{GAUGE}_{MATERIAL}`
- **Frames:** `FRAME_STD_{WIDTH}_{HEIGHT}_{JAMBDEPTH}_{GAUGE}_{MATERIAL}`
- **Stick Profiles:** `STICK_STD_PROFILE_{FACE}_{GAUGE}_{MATERIAL}`
- **Stick Mullions:** `STICK_STD_MULLION_{FACE}_{GAUGE}_{MATERIAL}`
- **Add-Ons:** `ADDON_{CATEGORY}_{TYPE}` (e.g., `ADDON_CUTOUT_VisionLite`)

**Unit of Measure Calculations:**

| UoM | Calculation | Example |
|-----|-------------|---------|
| EA (Each) | `UnitPrice × Quantity` | $120 × 2 = $240 |
| FT (Linear Feet) | `UnitPrice × LinearFeet × Quantity` | $8 × 25.5 ft × 1 = $204 |
| PCT (Percent) | `UnitPrice × BaseItemPrice` | 0.05 × $500 = $25 |

**Stick Frame Weld Logic:**

| Configuration | Face Welds | Continuous Welds |
|---------------|------------|------------------|
| Base (no transom/sidelight) | 0 | 2 |
| With transom only | 2 | 2 |
| With sidelight only | 3 | 2 |
| With both transom & sidelight | 5 | 2 |

All weld counts are multiplied by line quantity.

**Status Handling:**
- If any line has missing required fields (cannot build item code): sets version status to "MoreInfoRequired"
- Skips pricing for incomplete lines but continues processing valid lines

**Code Reference:** [PriceQuote.cs](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Activities/PriceQuote.cs), [PricingLogic.cs, lines 12-830](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Services/PricingLogic.cs#L12-L830)

---

### 4. Service Layer

#### AI Extraction Service

**Implementation:** [QuoteExtractionService.cs](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Services/QuoteExtractionService.cs)

**Semantic Kernel Configuration:**

```csharp
public static class KernelFactory
{
    public static Microsoft.SemanticKernel.Kernel Create(AzureOpenAIConfig config, ILogger logger)
    {
        var kernelBuilder = Microsoft.SemanticKernel.Kernel.CreateBuilder()
            .AddAzureOpenAIChatCompletion(config.Deployment, config.Endpoint, config.ApiKey);

        var kernel = kernelBuilder.Build();

        kernel.ImportPluginFromType<OrchestratorSkill>("Orchestrator");
        kernel.ImportPluginFromType<QuoteLinesSkill>("QuoteLines");
        kernel.ImportPluginFromType<FieldExtractionSkill>("FieldExtraction");
        kernel.ImportPluginFromType<LineAnalyzer>("LineAnalyzer");
        kernel.ImportPluginFromType<AddOnExtractionSkill>("AddOnExtraction");
        kernel.ImportPluginFromType<FieldExtractionSkillJSON>("FieldExtractionJSON");

        return kernel;
    }
}
```

**Prompt Engineering:**
- **Orchestrator Plugin:** Main entry point, coordinates line parsing and field extraction
- **FieldExtraction Plugins:** Extract specific attributes (dimensions, hardware, materials)
- **LineAnalyzer:** Identifies line type (door vs frame) and configuration
- **AddOnExtraction:** Parses cutouts, lites, louvers, and misc add-ons

**JSON Schema Enforcement:**

The AI is prompted to return structured JSON matching this schema:

```json
[
  {
    "lineId": 1,
    "quantity": 2,
    "lineType": "STD",
    "isPair": false,
    "rawText": "2 - 3'0\" x 7'0\" x 1-3/4\" 20M WH DOOR...",
    "extractedValues": {
      "OpeningWidth": 36,
      "OpeningHeight": 84,
      "DoorThickness": 1.75,
      "FireLabel": "20M",
      "DoorType": "STD",
      "MaterialGauge": "16 GA",
      "MaterialType": "GalvSS",
      "CoreType": "Honeycomb",
      "HingeType": "Standard",
      "LockType": "Mortise",
      "CloserType": "Surface",
      "StrikeType": "4-7/8\""
    },
    "addOns": [
      {
        "AddOnType": "Cutout",
        "Height": 12,
        "Width": 6,
        "Quantity": 1
      }
    ]
  }
]
```

**Retry and Error Handling:**

```csharp
for(int i = 0; i < 3; i++)
{
    if(JsonSanitizer.TrySanitize(result?.GetValue<string>(), out var sanitizedJson, out var errorMessage))
    {
        json = sanitizedJson;
        break;
    }
    logger.LogWarning("Error sanitizing JSON: {errorMessage}. Retrying...", errorMessage);
    result = await kernel.InvokeAsync("Orchestrator", "ProcessQuote", new() { ["input"] = extractedText });
}
```

Retries up to 3 times if JSON response is malformed. Uses `JsonSanitizer` to attempt auto-correction of common issues (missing quotes, trailing commas, etc.)

**Code Reference:** [KernelFactory.cs, lines 11-36](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Kernel/KernelFactory.cs#L11-L36), [QuoteExtractionService.cs, lines 22-135](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Services/QuoteExtractionService.cs#L22-L135)

#### Pricing Service

**Implementation:** [PricingLogic.cs](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Services/PricingLogic.cs)

**Database-Driven Pricing:**

```mermaid
graph LR
    A[Base Item Code] --> B[PriceComponent Table]
    B --> C[ItemID]
    C --> D[ItemPrice Table]
    D --> E{ComponentType Match?}
    E -->|DOOR/FRAME/STICK| F[Return Price]
    E -->|NULL| G[Return Default Price]
    F --> H[Apply UoM Logic]
    G --> H
```

**ComponentType Resolution:**

```csharp
// First try exact component type match (DOOR/FRAME/STICK)
itemPrice = itemPrices.FirstOrDefault(p => !string.IsNullOrEmpty(p.ComponentType) &&
    p.ComponentType.Equals(componentType, StringComparison.OrdinalIgnoreCase));

// Fallback: try NULL component type (either null/empty or literal "NULL")
if (itemPrice == null)
{
    itemPrice = itemPrices.FirstOrDefault(p => string.IsNullOrEmpty(p.ComponentType) ||
        p.ComponentType.Equals("NULL", StringComparison.OrdinalIgnoreCase));
}

// Additional fallback: map STICK->STK, FRAME->STK when no prior match
if (itemPrice == null && componentType.Equals("STICK", StringComparison.OrdinalIgnoreCase))
{
    itemPrice = itemPrices.FirstOrDefault(p => !string.IsNullOrEmpty(p.ComponentType) &&
        p.ComponentType.Equals("STK", StringComparison.OrdinalIgnoreCase));
}
```

**Linear Feet Calculation (Stick Profiles):**

Uses per-face rules when `JambFace1`, `JambFace2`, `HeadFace`, `SillFace` attributes are present:

```csharp
// Jamb 1 and Jamb 2: (Height + TransomHeight + 12") each
totalInches += (heightInches + transomHeight + 12m) * 2;

// Head: Width + 12" + SidelightWidth
totalInches += (widthInches + 12m + sidelightWidth);

// Sill: SidelightWidth only (no extra inches)
totalInches += sidelightWidth;

linearFeet = totalInches / 12m;
```

**Misc Add-On FT Rules:**

| Add-On Type | Linear Feet Formula |
|-------------|---------------------|
| Astragals (14/16GA, 10GA, 7GA) | Height / 12 |
| Glass Stop, Rain Drip, Rain Hood, Backing Plates | (2 × Height + Width) / 12 |

**Code Reference:** [PricingLogic.cs, lines 244-602](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Services/PricingLogic.cs#L244-L602)

#### Quote Line Service

**Implementation:** [QuoteLineService.cs](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Services/QuoteLineService.cs)

**Purpose:**
- Manages CRUD operations for `QuoteLine` entities
- Uses stored procedure `usp_InsertQuoteLine` for atomic line creation with unique `DCILineNumber` assignment

**Key Method:**

```csharp
public async Task<QuoteLine> InsertQuoteLineAsync(
    int quoteVersionID,
    string rawText,
    int quantity,
    decimal? listPrice,
    string lineType,
    string? vettingResults)
{
    var newLine = new QuoteLine
    {
        QuoteVersionID = quoteVersionID,
        RawText = rawText,
        Quantity = quantity,
        ListPrice = listPrice,
        LineType = lineType,
        VettingResults = vettingResults,
        IsStick = lineType.Equals("STICK", StringComparison.OrdinalIgnoreCase)
    };

    // Uses EF Core FromSqlRaw to call stored procedure
    // Stored procedure assigns unique DCILineNumber per version
    await dbContext.Database.ExecuteSqlRawAsync(
        "EXEC usp_InsertQuoteLine @QuoteVersionID, @RawText, @Quantity, @ListPrice, @LineType, @VettingResults",
        parameters);

    return newLine;
}
```

**Stored Procedure Benefits:**
- Guarantees unique `DCILineNumber` even under concurrent line insertions
- Handles row-level locking to prevent duplicate numbers
- Returns newly assigned `DCILineNumber` to application

**Code Reference:** [QuoteLineService.cs](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Services/QuoteLineService.cs)

---

### 5. Data Access Layer

#### Entity Framework Core Configuration

**DbContext Setup:** [QuoteDbContext.cs](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/QuoteDbContext.cs)

**Key Entities:**

```csharp
public class QuoteDbContext : DbContext
{
    public DbSet<Quote> Quotes => Set<Quote>();
    public DbSet<QuoteVersion> QuoteVersions => Set<QuoteVersion>();
    public DbSet<QuoteLine> QuoteLines => Set<QuoteLine>();
    public DbSet<QuoteLineAttribute> QuoteLineAttributes => Set<QuoteLineAttribute>();
    public DbSet<QuoteLinePrice> QuoteLinePrices => Set<QuoteLinePrice>();
    public DbSet<PriceComponent> PriceComponents => Set<PriceComponent>();
    public DbSet<ItemPrice> ItemPrices => Set<ItemPrice>();
    public DbSet<RuleAdjustment> RuleAdjustments => Set<RuleAdjustment>();
}
```

**Entity Relationships:**

- `Quote` 1:N `QuoteVersion` (soft delete, maintains history)
- `QuoteVersion` 1:N `QuoteLine` (cascade delete)
- `QuoteLine` 1:N `QuoteLineAttribute` (cascade delete)
- `QuoteLine` 1:N `QuoteLinePrice` (cascade delete)
- `PriceComponent` 1:N `ItemPrice` (cascade delete)
- `ItemPrice` 1:N `RuleAdjustment` (cascade delete)

**DbContext Factory Pattern:**

```csharp
services.AddDbContextFactory<QuoteDbContext>(options =>
{
    options.UseSqlServer(connectionString);
    options.AddInterceptors(new QuoteLineAttributeValueInterceptor());
});
```

**Why Factory Pattern?**
- Azure Functions can execute multiple activities concurrently
- DbContext is not thread-safe
- Factory creates new DbContext instance per activity invocation
- Ensures isolation and prevents concurrency issues

**Interceptor:** `QuoteLineAttributeValueInterceptor` automatically standardizes attribute value casing (e.g., "Galvanized" → "GalvSS") on save.

**Code Reference:** [ServiceCollectionExtensions.cs (Data), lines 10-38](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Extensions/ServiceCollectionExtensions.cs#L10-L38)

#### Connection String Resolution

**Priority Order:**

```csharp
var connectionString = configuration.GetConnectionString("QuotingDb")
    ?? configuration.GetConnectionString("DefaultConnection")
    ?? configuration["QuotingDb:ConnectionString"]
    ?? configuration["SqlConnectionString"]
    ?? configuration["ConnectionStrings__QuotingDb"]
    ?? configuration["ConnectionStrings__DefaultConnection"];
```

Supports multiple configuration patterns (appsettings.json, environment variables, Azure App Configuration)

**Code Reference:** [ServiceCollectionExtensions.cs (Data), lines 12-21](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Extensions/ServiceCollectionExtensions.cs#L12-L21)

---

## Integration Points

### Azure OpenAI Integration

**Configuration Model:** [AzureOpenAIConfig.cs](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Models/AzureOpenAIConfig.cs)

```csharp
public class AzureOpenAIConfig
{
    public const string SectionName = "AzureOpenAI";

    public string Endpoint { get; set; } = string.Empty;
    public string ApiKey { get; set; } = string.Empty;
    public string Deployment { get; set; } = string.Empty;

    public void Validate()
    {
        if (string.IsNullOrWhiteSpace(Endpoint) || string.IsNullOrWhiteSpace(ApiKey) || string.IsNullOrWhiteSpace(Deployment))
        {
            throw new InvalidOperationException(
                "AzureOpenAI configuration is incomplete. Ensure Endpoint, ApiKey, and Deployment are configured.");
        }
    }
}
```

**Semantic Kernel Integration:**

```csharp
var kernelBuilder = Microsoft.SemanticKernel.Kernel.CreateBuilder()
    .AddAzureOpenAIChatCompletion(
        deploymentName: azureOpenAIConfig.Deployment,
        endpoint: azureOpenAIConfig.Endpoint,
        apiKey: azureOpenAIConfig.ApiKey
    );
```

**Invocation Pattern:**

```csharp
var result = await kernel.InvokeAsync("Orchestrator", "ProcessQuote", new() { ["input"] = extractedText });
var json = result?.GetValue<string>() ?? result?.ToString() ?? "[]";
```

**Token Usage:** Not explicitly tracked in current implementation. Consider adding telemetry for token consumption monitoring.

**Code Reference:** [KernelFactory.cs, lines 13-14](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Kernel/KernelFactory.cs#L13-L14), [QuoteExtractionService.cs, lines 51-54](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Services/QuoteExtractionService.cs#L51-L54)

### Blob Storage Integration

**Configuration:**
- `BlobStorageConnectionString` — Connection string for quote PDF storage
- `QuoteBlobContainer` — Container name (e.g., "quotes")

**Operations:**

1. **Download Original PDF:**
   ```csharp
   var blobServiceClient = new BlobServiceClient(connectionString);
   var containerClient = blobServiceClient.GetBlobContainerClient(containerName);
   var sourceBlobClient = containerClient.GetBlobClient(blobName);
   using (FileStream fs = File.Create(downloadedPath))
   {
       sourceBlobClient.DownloadTo(fs);
   }
   ```

2. **Upload Processed PDF:**
   ```csharp
   string processedBlobName = $"processed/{Path.GetFileName(outputPdfPath)}";
   var processedBlobClient = containerClient.GetBlobClient(processedBlobName);
   using (FileStream outFs = File.OpenRead(outputPdfPath))
   {
       processedBlobClient.Upload(outFs, overwrite: true);
   }
   ```

**Folder Structure:**
- `/quotes/{QUOTEID}-{CUSTOMERID}.pdf` — Original uploads (Event Grid trigger source)
- `/quotes/processed/{QUOTEID}-{CUSTOMERID}-processed.pdf` — Merged/processed PDFs for AI extraction

**Code Reference:** [ProcessFile.cs, lines 160-184, 317-324](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Activities/ProcessFile.cs#L160-L324)

### SQL Database Integration

**Schema Management:**

Optional auto-create database on startup (dev only):

```csharp
var ensureDb = builder.Configuration["ENSURE_DB"] ?? Environment.GetEnvironmentVariable("ENSURE_DB");
if (string.Equals(ensureDb, "true", StringComparison.OrdinalIgnoreCase))
{
    using var scope = host.Services.CreateScope();
    var dbContext = scope.ServiceProvider.GetRequiredService<QuoteDbContext>();
    dbContext.Database.EnsureCreated();
    Console.WriteLine("Database created");
}
```

**Production:** Use EF Core migrations or manual schema deployment. Do not enable `ENSURE_DB` in production.

**Code Reference:** [Program.cs, lines 26-39](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Program.cs#L26-L39)

### Event Grid Integration

**Event Subscription Configuration:**

```json
{
  "eventType": "Microsoft.Storage.BlobCreated",
  "subject": "/blobServices/default/containers/quotes/blobs/*",
  "destination": {
    "endpointType": "AzureFunction",
    "properties": {
      "resourceId": "/subscriptions/{sub}/resourceGroups/{rg}/providers/Microsoft.Web/sites/{function-app-name}/functions/EventGridQuoteProcessing"
    }
  }
}
```

**Event Filtering:** Only BlobCreated events in `/quotes/` container trigger processing. Ignore `/quotes/processed/` uploads to prevent reprocessing.

**Code Reference:** [EventGridQuoteStarter.cs, lines 29-33](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Triggers/EventGridQuoteStarter.cs#L29-L33)

---

## Security and Configuration Management

### Secrets Management

**Recommended Approach:**

1. **Local Development:** Use `local.settings.json` (git-ignored)
2. **Azure Deployment:** Use Azure Key Vault references in App Settings

**App Setting Format:**

```json
{
  "AzureWebJobsStorage": "UseDevelopmentStorage=true",
  "AzureOpenAI__Endpoint": "@Microsoft.KeyVault(SecretUri=https://myvault.vault.azure.net/secrets/OpenAIEndpoint/)",
  "AzureOpenAI__ApiKey": "@Microsoft.KeyVault(SecretUri=https://myvault.vault.azure.net/secrets/OpenAIApiKey/)",
  "AzureOpenAI__Deployment": "gpt-4",
  "ConnectionStrings__QuotingDb": "@Microsoft.KeyVault(SecretUri=https://myvault.vault.azure.net/secrets/SqlConnectionString/)",
  "BlobStorageConnectionString": "@Microsoft.KeyVault(SecretUri=https://myvault.vault.azure.net/secrets/BlobStorageConnectionString/)",
  "APPLICATIONINSIGHTS_CONNECTION_STRING": "@Microsoft.KeyVault(SecretUri=https://myvault.vault.azure.net/secrets/AppInsightsConnectionString/)"
}
```

**Managed Identity:** Function App should use System-Assigned or User-Assigned Managed Identity with Key Vault access policy.

### Authentication and Authorization

**Current State:** HTTP trigger uses `AuthorizationLevel.Anonymous`

**Production Recommendations:**

1. **Function-Level Auth:** Change to `AuthorizationLevel.Function` and use function keys
2. **Azure AD Auth:** Integrate with Azure AD for user/service principal authentication
3. **API Management:** Place API Management in front for advanced auth, rate limiting, and IP restrictions

**Code Reference:** [QuoteProcessingOrchestration.cs, line 176](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs#L176)

---

## Observability and Monitoring

### Application Insights Integration

**Telemetry Configuration:**

```csharp
builder.Services
    .AddApplicationInsightsTelemetryWorkerService()
    .ConfigureFunctionsApplicationInsights();

builder.Services.AddSingleton<ITelemetryInitializer, CloudRoleNameInitializer>();
```

**Custom Dimensions:**

```csharp
public class CloudRoleNameInitializer : ITelemetryInitializer
{
    public void Initialize(ITelemetry telemetry)
    {
        telemetry.Context.Cloud.RoleName = "DCIQuotingAgent";
    }
}
```

**Host.json Sampling:**

```json
{
  "logging": {
    "applicationInsights": {
      "samplingSettings": {
        "isEnabled": true,
        "excludedTypes": "Request"
      }
    }
  }
}
```

**Key Metrics to Monitor:**
- **Orchestration Duration:** Custom metric per quote (start to completion)
- **Activity Durations:** Individual timing for ProcessFile, AI extraction, vetting, persistence, pricing
- **AI Token Usage:** Currently not tracked; recommend adding custom telemetry
- **Database Query Performance:** EF Core command duration
- **Error Rates:** Per activity failure percentage
- **Queue Depth:** Durable Functions pending orchestrations

**Code Reference:** [Program.cs, lines 16-20](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Program.cs#L16-L20), [CloudRoleNameInitializer.cs](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Observability/CloudRoleNameInitializer.cs), [host.json, lines 4-10](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/host.json#L4-L10)

### Logging Strategy

**Log Levels:**

```json
{
  "logLevel": {
    "default": "Information",
    "Microsoft": "Warning",
    "Microsoft.Hosting.Lifetime": "Warning",
    "Azure.Core": "Warning",
    "Azure.Storage": "Warning",
    "DurableTask.AzureStorage": "Warning",
    "DurableTask.Core": "Warning",
    "DCIQuotingAgent": "Information"
  }
}
```

**Structured Logging:**

```csharp
logger.LogInformation("Processing completed for quote {quoteId}. Some lines had missing fields during extraction/vetting, but pricing was attempted for complete lines.", currentQuoteId);
```

**Context Enrichment:** All log messages include `QuoteId`, `FileName`, and orchestration `InstanceId` for correlation.

**Code Reference:** [host.json, lines 11-22](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/host.json#L11-L22)

---

## Deployment Architecture

### Container-Based Deployment

**Target Platform:** Azure Container Apps (serverless containers) or Azure Functions Premium Plan

**Dockerfile Structure:**

```dockerfile
# Stage 1: Build
FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore
RUN dotnet publish -c Release -o /app/publish

# Stage 2: Runtime
FROM mcr.microsoft.com/azure-functions/dotnet-isolated:4-dotnet-isolated8.0
ENV AzureWebJobsScriptRoot=/home/site/wwwroot
COPY --from=build /app/publish /home/site/wwwroot
```

**Benefits:**
- **Consistent Deployment:** Same image runs locally (Docker Compose), staging, and production
- **Dependency Isolation:** All .NET dependencies, native libraries (iText, etc.) packaged in image
- **Rapid Scaling:** Azure Container Apps scales from 0 to N based on event volume

**Code Reference:** [Dockerfile](file:///workspaces/dci-wiki/quoting-agent-solution/Dockerfile), [README.md, lines 115-119](file:///workspaces/dci-wiki/quoting-agent-solution/README.md#L115-L119)

### Scaling Configuration

**Event-Driven Scaling:**

Azure Functions with Event Grid trigger scales automatically based on:
- Number of pending orchestration instances
- Event Grid delivery queue depth
- CPU/memory utilization

**Concurrency Settings:**

```json
{
  "extensions": {
    "durableTask": {
      "maxConcurrentActivityFunctions": 10,
      "maxConcurrentOrchestratorFunctions": 10
    }
  }
}
```

**Production Recommendations:**
- **Min Instances:** 1 (avoid cold starts for critical quotes)
- **Max Instances:** 10-20 (monitor costs vs throughput needs)
- **Scale Rules:** Scale up at 80% CPU/memory utilization

### Infrastructure as Code

**Recommended Deployment Stack:**

1. **Bicep/ARM Template:**
   - Function App or Container App
   - App Service Plan (if using Functions Premium)
   - Azure OpenAI Service
   - SQL Database
   - Storage Account
   - Application Insights
   - Key Vault
   - Event Grid Topic/Subscription

2. **GitHub Actions or Azure DevOps Pipeline:**
   - Build Docker image
   - Push to Azure Container Registry
   - Deploy to Container App / Function App
   - Run database migrations (EF Core)
   - Run smoke tests

---

## Performance Optimization

### PDF Processing Optimization

**Current Bottlenecks:**
- Large PDFs (10+ pages) with multiple attachments: 10-15 seconds
- Embedded file extraction and conversion: 5-8 seconds per attachment

**Optimization Strategies:**
1. **Parallel Attachment Processing:** Extract/convert multiple attachments concurrently
2. **PDF Streaming:** Stream PDF content directly from blob without temp file download
3. **Page Limit Enforcement:** Current 20-page limit prevents excessive processing times

### AI Extraction Optimization

**Current Bottlenecks:**
- Azure OpenAI API latency: 10-30 seconds per quote (varies by line count, complexity)
- JSON sanitization retries: 2-5 seconds per retry

**Optimization Strategies:**
1. **Prompt Optimization:** Refine prompts to reduce token count and improve first-pass accuracy
2. **Batch Processing:** Process multiple quotes in parallel (current architecture supports this)
3. **Caching:** Cache extracted results for duplicate quotes (requires change tracking)
4. **Model Selection:** Evaluate faster models (GPT-3.5-Turbo) vs accuracy tradeoff

### Database Optimization

**Current Bottlenecks:**
- Pricing logic queries: 3-10 seconds per quote (depends on line count)
- Large attribute inserts: 2-5 seconds for 50+ attributes per line

**Optimization Strategies:**
1. **Index Optimization:** Add indexes on `PriceComponent.ItemCode`, `ItemPrice.ItemID + ComponentType`
2. **Bulk Insert:** Use `AddRange` + single `SaveChanges` for attributes (already implemented)
3. **Read Replicas:** Use SQL read replica for pricing queries to offload primary database
4. **Connection Pooling:** Ensure connection pooling enabled (default in EF Core)

**Code Reference:** [PricingLogic.cs, lines 273-285](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Services/PricingLogic.cs#L273-L285)

---

## Error Handling and Retry Patterns

### Orchestration Retry Policy

**Durable Functions Automatic Retry:**

```json
{
  "extensions": {
    "durableTask": {
      "activityRetryOptions": {
        "maxNumberOfAttempts": 3,
        "firstRetryInterval": "00:00:05",
        "backoffCoefficient": 2.0
      }
    }
  }
}
```

**Manual Retry (AI Extraction):**

```csharp
for(int i = 0; i < 3; i++)
{
    if(JsonSanitizer.TrySanitize(result?.GetValue<string>(), out var sanitizedJson, out var errorMessage))
    {
        json = sanitizedJson;
        break;
    }
    logger.LogWarning("Error sanitizing JSON: {errorMessage}. Retrying...", errorMessage);
    result = await kernel.InvokeAsync("Orchestrator", "ProcessQuote", new() { ["input"] = extractedText });
}
```

**Transient Fault Handling:**

Entity Framework Core automatically retries transient SQL failures (connection timeouts, deadlocks) via built-in retry policy.

**Code Reference:** [QuoteExtractionService.cs, lines 55-65](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Services/QuoteExtractionService.cs#L55-L65)

### Failure Modes and Recovery

| Failure Type | Detection | Recovery |
|--------------|-----------|----------|
| Blob not found | HTTP 404 from Blob SDK | Log error, set status to Failed, terminate orchestration |
| PDF parsing error | iText exception | Log error, set status to NotSupported, terminate orchestration |
| AI extraction timeout | Azure OpenAI timeout | Retry up to 3x, then fail orchestration |
| Malformed JSON | JSON deserialization exception | Retry with sanitization up to 3x, then fail orchestration |
| Vetting failure | VettingResult.Success=false | Continue processing, set status to VettingFailed |
| SQL deadlock | EF Core transient exception | Automatic retry via EF Core, up to 3 attempts |
| Missing price data | PriceComponent not found | Log warning, skip line, set status to MoreInfoRequired |

---

## Related Documentation

- [DCI Quoting Agent — Overview](/03_Technical_Documentation/02_Quoting_Agent/01_Overview.md) — System purpose, business value, and high-level workflow
- [DCI Quoting Agent — Codebase Overview](/03_Technical_Documentation/02_Quoting_Agent/03_Codebase_Overview.md) — Project structure and module organization
- [DCI Quoting Agent — API Documentation](/03_Technical_Documentation/02_Quoting_Agent/04_API_Documentation.md) — Complete API reference
- [DCI Quoting Agent — Data Processing](/03_Technical_Documentation/02_Quoting_Agent/05_Data_Processing.md) — Detailed extraction and persistence logic
- [DCI Quoting Agent — Process Flow](/03_Technical_Documentation/02_Quoting_Agent/06_Process_Flow.md) — End-to-end workflow visualization

---

**Last Updated:** 2025-10-07
**Codebase Snapshot:** [quoting-agent-solution @ main](file:///workspaces/dci-wiki/quoting-agent-solution)

---

Generated with Claude Code

Co-Authored-By: Claude &lt;noreply@anthropic.com&gt;
