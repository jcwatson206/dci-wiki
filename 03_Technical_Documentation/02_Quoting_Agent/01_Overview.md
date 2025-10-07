---
title: "DCI Quoting Agent — Overview"
owner: "Crowe AI Team"
last_updated: "2025-10-07"
classification: "Internal - Confidential"
tags: ["quoting-agent", "azure-functions", "semantic-kernel", "document-processing", "ai-extraction"]
status: "Published"
completion: 100
code_reference:
  repo: "quoting-agent-solution"
  branch: "main"
  files:
    - "/README.md"
    - "/src/DCIQuotingAgent.FunctionApp/Program.cs"
    - "/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs"
    - "/src/DCIQuotingAgent.AI/Services/QuoteExtractionService.cs"
    - "/src/DCIQuotingAgent.Data/Services/PricingLogic.cs"
  last_synced: "2025-10-07"
---

# DCI Quoting Agent — Overview

> **Note:** This documentation is generated from the actual codebase.
> Do not edit code from this wiki. For implementation changes, modify the code repository directly.

## Purpose

The **DCI Quoting Agent** is an AI-powered Azure Functions solution that automates the processing of Request for Quote (RFQ) documents for door and frame manufacturing. The system receives PDF quote requests, extracts structured product specifications using AI, validates business rules, calculates pricing, and persists results to a SQL database.

**Code Reference:** [README.md, lines 3-8](file:///workspaces/dci-wiki/quoting-agent-solution/README.md#L3-L8)

---

## Business Value

### Automation Capabilities

The Quoting Agent eliminates manual data entry and reduces quote processing time by:

1. **Automated Document Processing** — Accepts PDF files from Azure Blob Storage, extracts embedded attachments (RTF, DOCX), merges multi-page documents, and prepares content for AI extraction
2. **AI-Powered Data Extraction** — Uses Azure OpenAI with Semantic Kernel to extract door/frame specifications, dimensions, materials, hardware, and add-ons from unstructured text
3. **Business Rule Validation** — Applies 40+ domain-specific vetting rules covering fire ratings, material compatibility, dimensional constraints, and safety requirements
4. **Automated Pricing Calculation** — Computes line-item and total pricing based on materials, dimensions, add-ons, and quantity breaks
5. **Workflow Orchestration** — Coordinates multi-step processing using Durable Functions with status tracking and error recovery

**Code Reference:** [QuoteProcessingOrchestration.cs, lines 16-172](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs#L16-L172)

### Supported Product Lines

The system processes the following product types:

- **Door Types:** Standard (STD), R Series, VES, Bullet Resistant (BR), Dutch doors
- **Frame Types:** Standard 3-sided frames, flush frames, double egress frames, stick-built frames
- **Specialty Products:** Fire-rated assemblies (20-180 minutes), lead-lined doors, temperature-rise cores

**Code Reference:** [PersistData.cs, lines 101-108](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Activities/PersistData.cs#L101-L108)

---

## Key Technology Components

### Azure Functions (Isolated Worker)

The solution runs on **.NET 8.0 isolated worker process** for improved performance and deployment isolation.

**Configuration:** [Program.cs, lines 12-14](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Program.cs#L12-L14)

```csharp
var builder = FunctionsApplication.CreateBuilder(args);
builder.ConfigureFunctionsWebApplication();
```

### Durable Functions for Orchestration

Uses **Microsoft.Azure.Functions.Worker.Extensions.DurableTask** to manage stateful workflows across multiple activities.

**Orchestration Pattern:** [QuoteProcessingOrchestration.cs, lines 15-172](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs#L15-L172)

The orchestration coordinates five sequential activities:
1. **ProcessFile** — Download and prepare PDF
2. **RouteForDataExtraction** — AI extraction of quote lines
3. **Vetting** — Business rule validation
4. **PersistData** — Save to SQL database
5. **PriceQuote** — Calculate pricing

Each activity is fault-tolerant with detailed error logging and custom status tracking.

### Semantic Kernel for AI Extraction

The system uses **Microsoft Semantic Kernel** with Azure OpenAI to extract structured data from unstructured PDF text.

**AI Configuration:** [ServiceCollectionExtensions.cs, lines 13-41](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Extensions/ServiceCollectionExtensions.cs#L13-L41)

```csharp
public static IServiceCollection AddQuoteExtractionAI(this IServiceCollection services, IConfiguration configuration)
{
    var azureOpenAIConfig = new AzureOpenAIConfig();
    configuration.GetSection(AzureOpenAIConfig.SectionName).Bind(azureOpenAIConfig);
    azureOpenAIConfig.Validate();

    services.AddScoped<IQuoteExtractionService, QuoteExtractionService>(sp =>
        new QuoteExtractionService(sp.GetRequiredService<ILogger<QuoteExtractionService>>(), azureOpenAIConfig));

    return services;
}
```

**Kernel Initialization:** [KernelFactory.cs, lines 11-36](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Kernel/KernelFactory.cs#L11-L36)

The kernel is configured with:
- Azure OpenAI Chat Completion endpoint
- Multiple skill plugins (Orchestrator, FieldExtraction, LineAnalyzer, AddOnExtraction)
- JSON sanitization and retry logic for robust extraction

### Entity Framework Core for Data Access

**Database Configuration:** [ServiceCollectionExtensions.cs, lines 10-38](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Extensions/ServiceCollectionExtensions.cs#L10-L38)

```csharp
services.AddDbContextFactory<QuoteDbContext>(options =>
{
    options.UseSqlServer(connectionString);
    options.AddInterceptors(new QuoteLineAttributeValueInterceptor());
});
services.AddScoped<PricingLogic>();
services.AddScoped<QuoteLineService>();
```

Uses **DbContextFactory** pattern for multi-threaded Azure Functions execution, with an interceptor for attribute value normalization.

### Application Insights Telemetry

**Observability Configuration:** [Program.cs, lines 16-20](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Program.cs#L16-L20)

```csharp
builder.Services
    .AddApplicationInsightsTelemetryWorkerService()
    .ConfigureFunctionsApplicationInsights();

builder.Services.AddSingleton<ITelemetryInitializer, CloudRoleNameInitializer>();
```

**Host Configuration:** [host.json, lines 3-26](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/host.json#L3-L26)

Sampling is enabled with request exclusion to optimize telemetry costs while maintaining detailed logging for orchestration activities.

---

## High-Level Workflow

### 1. Trigger Mechanism

**Event Grid Trigger:** [EventGridQuoteStarter.cs, lines 13-70](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Triggers/EventGridQuoteStarter.cs#L13-L70)

```csharp
[Function("EventGridQuoteProcessing")]
public async Task Run(
    [EventGridTrigger] EventGridEvent eventGridEvent,
    [DurableClient] DurableTaskClient client,
    FunctionContext context)
{
    if (!string.Equals(eventGridEvent.EventType, EventTypes.StorageBlobCreatedEvent, StringComparison.OrdinalIgnoreCase))
    {
        logger.LogInformation("Ignoring non-BlobCreated event type: {type}", eventGridEvent.EventType);
        return;
    }

    StorageBlobCreatedEventData? data = eventGridEvent.Data.ToObjectFromJson<StorageBlobCreatedEventData>(SerializerOptions);
    string fileName = GetFileNameFromUrl(data.Url);
    (string? quoteId, string? customerId) = TryParseQuoteAndCustomerIds(fileName);

    string instanceId = await client.ScheduleNewOrchestrationInstanceAsync(
        nameof(QuoteProcessingOrchestration), input);
}
```

The system listens for **Microsoft.Storage.BlobCreated** events on a configured container. File names follow the pattern `{QUOTEID}-{CUSTOMERID}.pdf`.

**Alternative HTTP Trigger:** [QuoteProcessingOrchestration.cs, lines 174-211](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs#L174-L211)

For manual testing, quotes can be triggered via HTTP POST to `/api/QuoteProcessingOrchestration_HttpStart` with JSON payload containing `blobUrl`, `fileName`, `quoteId`, and `customerId`.

### 2. Document Processing

**File Processing Activity:** [ProcessFile.cs, lines 24-368](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Activities/ProcessFile.cs#L24-L368)

**Key Operations:**

1. **Quote/Version Initialization** (lines 60-133):
   - Parses QuoteID and VersionID from filename using regex pattern `^(?<qid>\d+)-(?<rev>[^.]+)`
   - Creates or increments Quote and QuoteVersion records in SQL
   - Sets version status to "Processing"

2. **PDF Download** (lines 176-184):
   - Downloads blob from Azure Storage to temporary directory
   - Validates PDF format (rejects non-PDF files with "NotSupported" status)

3. **Embedded File Extraction** (lines 193-303):
   - Scans PDF for embedded attachments using iText library
   - Extracts and converts RTF/DOCX files to PDF
   - Merges attachments with outer PDF while filtering blank pages

4. **Page Limit Enforcement** (lines 305-314):
   - Maximum 20 pages per processed document
   - Sets "NotSupported" status if exceeded

5. **Processed File Upload** (lines 317-324):
   - Uploads merged PDF to `processed/` container prefix
   - Returns new blob URL for downstream activities

### 3. AI Data Extraction

**Extraction Service:** [QuoteExtractionService.cs, lines 35-135](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Services/QuoteExtractionService.cs#L35-L135)

**Extraction Pipeline:**

1. **Text Extraction:** Uses iText PdfTextLoader to extract raw text from PDF
2. **AI Invocation:** Calls Semantic Kernel "Orchestrator" plugin with extracted text as input
3. **JSON Sanitization:** Retries up to 3 times if AI response contains malformed JSON
4. **Schema Mapping:** Deserializes JSON to `OrchestratorQuoteLine` structures and maps to shared `QuoteLine` model

**Mapped Fields per Line Type:**

- **Doors:** Width, Height, DoorThickness, FireLabel, DoorType, MaterialGauge, MaterialType, CoreType, HingeType, LockType, CloserType, StrikeType, AddOns, IsPair
- **Frames:** Width, Height, JambDepth, FireLabel, ProfileType, MaterialGauge, MaterialType, HingeType, StrikeType, CloserType, WeldType, Finish, BaseAnchorType, JambAnchorType, AddOns
- **Stick Frames:** All frame fields plus StickType, JambFace1, JambFace2, HeadFace, MullionFace, SidelightWidth, TransomHeight, SillFace

**Code Reference:** [QuoteExtractionService.cs, lines 137-294](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Services/QuoteExtractionService.cs#L137-L294)

### 4. Business Rule Vetting

**Vetting Activity:** [Vetting.cs, lines 11-1108](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Activities/Vetting.cs#L11-L1108)

Applies 40+ validation rules across multiple categories:

**Door Validation Rules:**
- Cutout area vs fire label restrictions (lines 276-327)
- Polyurethane core fire rating prohibition (lines 329-341)
- Polystyrene core with CVR lock restriction (lines 343-355)
- Door thickness and fire label compatibility (lines 371-400)
- Bullet resistant door constraints (lines 525-642)
- Lead-lined door hardware restrictions (lines 645-680)
- Integral lite dimensional limits (lines 772-826)
- Louver fire rating restrictions (lines 868-900)

**Frame Validation Rules:**
- Opening height vs fire label (lines 405-433)
- Weld type vs opening height (lines 436-463)
- Anchor type and construction compatibility (lines 489-504)
- Fire-rated gauge requirements (lines 506-521)
- Frame type-specific opening limits (lines 904-1015)
- Jamb depth constraints (lines 1073-1103)

**Output:** Each line receives a `VettingMessages` array with human-readable error descriptions. If vetting fails, version status is set to "VettingFailed".

### 5. Data Persistence

**Persistence Activity:** [PersistData.cs, lines 40-606](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Activities/PersistData.cs#L40-L606)

**Key Operations:**

1. **Pair Door Splitting** (lines 114-450):
   - Detects `IsPair=true` on doors
   - Splits pairs with different lock/strike types into two lines
   - For single lock/strike: doubles quantity, halves width (if >60 inches)

2. **Fire Label Normalization** (lines 18-29):
   - Standardizes fire labels to format: `{Material}-{Minutes} {Type}`
   - Example: "WH-90 Door" or "WH-60 Frame"

3. **Line Type Normalization** (lines 31-38):
   - Maps door types (STD, R, VES, BR, DUTCH) to stored "DOOR" type
   - Maps frame types (FRAME, STICK) to stored "FRAME" type
   - Preserves original type in `Construction` or `DoorType` attribute

4. **Attribute Persistence** (lines 464-593):
   - Stores all extracted fields as `QuoteLineAttribute` records
   - Groups add-ons by `AddOnID` with companion attributes (Quantity, Height, Width)
   - Applies attribute value casing standardization via interceptor

5. **Vetting Message Storage:**
   - Persists vetting messages to `QuoteLine.VettingResults` column (lines 282-287)

### 6. Pricing Calculation

**Pricing Logic:** [PricingLogic.cs, lines 12-830](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Services/PricingLogic.cs#L12-L830)

**Pricing Pipeline:**

1. **Base Item Code Generation** (lines 129-242):
   - Constructs item codes from line attributes
   - Example door code: `DOOR_STD_{WIDTH}_{HEIGHT}_{CORE}_{GAUGE}_{MATERIAL}`
   - Example frame code: `FRAME_STD_{WIDTH}_{HEIGHT}_{JAMBDEPTH}_{GAUGE}_{MATERIAL}`
   - Skips lines with missing required fields, sets version status to "MoreInfoRequired"

2. **Price Component Lookup** (lines 244-350):
   - Queries `PriceComponent` and `ItemPrice` tables for each base item code
   - Resolves component type (DOOR/FRAME/STICK) to find correct price record
   - Falls back to NULL component type if specific type not found

3. **Unit of Measure Pricing** (lines 365-498):
   - **EA (Each):** `Price × Quantity`
   - **PCT (Percent):** `Price × BaseItemPrice` (reserved for future adjustments)
   - **FT (Linear Feet):**
     - **Stick Profiles:** Calculated from jamb/head/sill faces with 12-inch allowances (lines 390-461)
     - **Stick Mullions:** Width (transom) + Height (sidelight) in feet (lines 464-488)
     - **Misc Add-ons:** Height-driven or perimeter-driven based on add-on type (lines 785-799)

4. **Misc Add-On Quantity Calculation** (lines 352-363, 809-829):
   - Multiplies line quantity by add-on-specific quantity attribute
   - Example: 2 doors × 3 bumpers = 6 EA pricing

5. **Weld Price Injection for Stick Frames** (lines 512-598):
   - Automatically adds face weld and continuous weld line items
   - Calculates weld count based on transom/sidelight presence:
     - Base (no transom/sidelight): 2 continuous welds
     - With transom only: 2 continuous + 2 face welds
     - With sidelight only: 2 continuous + 3 face welds
     - With both: 2 continuous + 5 face welds
   - Multiplies weld count by line quantity

6. **Price Persistence** (lines 99-118):
   - Inserts `QuoteLinePrice` records for each item code
   - Updates `QuoteLine.TotalPrice` with calculated total
   - Composite key: `(QuoteLinePriceID, VersionID)`

**Total Price Calculation:** [PricingLogic.cs, lines 604-634](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Services/PricingLogic.cs#L604-L634)

```csharp
public decimal CalculateTotalPrice(List<QuoteLinePrice> quoteLines)
{
    var totalPrice = 0m;
    if (quoteLines.Count > 0)
    {
        var baseNet = quoteLines[0].NetPrice ?? 0m;

        for (int i = 0; i < quoteLines.Count; i++)
        {
            if (quoteLines[i].PriceUoM == "EA")
            {
                totalPrice += quoteLines[i].NetPrice ?? 0m;
            }
            else if (quoteLines[i].PriceUoM == "PCT")
            {
                var pct = quoteLines[i].NetPrice ?? 0m;
                totalPrice += baseNet * pct;
            }
            else if (quoteLines[i].PriceUoM == "FT")
            {
                totalPrice += quoteLines[i].NetPrice ?? 0m;
            }
        }
    }
    return totalPrice;
}
```

---

## Performance Metrics and Monitoring

### Orchestration Status Tracking

**Custom Status Updates:** [QuoteProcessingOrchestration.cs, lines 28-172](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs#L28-L172)

The orchestration sets custom status at each phase:
- `starting` — Orchestration initialized
- `download-and-process-file` — PDF processing in progress
- `data-extraction` — AI extraction in progress
- `vetting` — Business rule validation in progress
- `persist-to-sql` — Database persistence in progress
- `price-quote` — Pricing calculation in progress
- `completed` — All phases successful
- `completed-with-missing-fields` — Some lines require manual review
- `not-supported` — File type or page count exceeds limits
- `{step}:failed` — Phase-specific failure with error message

**Status Query:** Poll `statusQueryGetUri` returned from orchestration start to track progress.

### Database Status Tracking

**Quote Version Status Values:**
- `Processing` — Initial status on file upload
- `VettingFailed` — Business rule validation failed
- `MoreInfoRequired` — Some lines have missing required fields (cannot price)
- `NotSupported` — File type or page count not supported
- `Failed` — Unexpected error during processing
- `Completed` — All phases successful (implicit, no failures)

**Code Reference:** [ProcessFile.cs, lines 143-154](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Activities/ProcessFile.cs#L143-L154), [PricingLogic.cs, lines 231-238](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Services/PricingLogic.cs#L231-L238)

### Application Insights Metrics

**Telemetry Configuration:** [host.json, lines 4-26](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/host.json#L4-L26)

**Key Metrics:**
- **Request sampling:** Enabled with "Request" type excluded to reduce volume
- **Custom dimensions:** CloudRoleName set to "DCIQuotingAgent" via telemetry initializer
- **Log levels:** Information-level logging for DCIQuotingAgent namespace, Warning for Azure SDK components

**Performance Expectations:**
- **PDF Processing:** 5-15 seconds (depends on file size, attachment count)
- **AI Extraction:** 10-30 seconds per quote (depends on complexity, line count)
- **Vetting:** <1 second (in-memory rule evaluation)
- **Persistence:** 2-5 seconds (depends on line count, attribute count)
- **Pricing:** 3-10 seconds (depends on line count, add-on count, database query time)

**Total SLA:** Most quotes process in 30-60 seconds end-to-end.

### Error Handling and Retry

**Orchestration-Level Error Handling:** [QuoteProcessingOrchestration.cs, lines 47-62, 66-93, 96-113, 117-132, 135-154](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs#L47-L154)

Each activity is wrapped in try-catch with:
- Detailed error logging including QuoteId and FileName context
- Custom status set to `{step}:failed` with error message
- Orchestration throws exception to trigger Durable Functions retry policy

**AI Extraction Retry:** [QuoteExtractionService.cs, lines 55-65](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.AI/Services/QuoteExtractionService.cs#L55-L65)

JSON sanitization is retried up to 3 times if AI response is malformed:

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

**Database Retry:** Durable Functions automatically retries transient database failures based on Azure Storage retry policies.

---

## Configuration Requirements

### Required Environment Variables

**Azure OpenAI:**
- `AzureOpenAI__Endpoint` — Azure OpenAI service endpoint
- `AzureOpenAI__ApiKey` — Authentication key
- `AzureOpenAI__Deployment` — Chat completion deployment name

**Azure Storage:**
- `AzureWebJobsStorage` — Durable Functions state storage (can use Azurite locally)
- `BlobStorageConnectionString` — Quote PDF blob storage
- `QuoteBlobContainer` — Container name for incoming PDFs

**SQL Database:**
- `ConnectionStrings__QuotingDb` or `SqlConnectionString` — SQL Server connection string

**Application Insights:**
- `APPLICATIONINSIGHTS_CONNECTION_STRING` — Telemetry endpoint

**Optional:**
- `ENSURE_DB` — Set to "true" to auto-create database on startup (dev only)

**Code Reference:** [Program.cs, lines 27-34](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Program.cs#L27-L34), [ServiceCollectionExtensions.cs (Data), lines 12-21](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.Data/Extensions/ServiceCollectionExtensions.cs#L12-L21)

### Local Development Setup

**Local Settings File:** `src/DCIQuotingAgent.FunctionApp/local.settings.json` (see `local.settings.example.json` for template)

**Run without Docker:**
```bash
dotnet build
cd src/DCIQuotingAgent.FunctionApp
func start
```

**Run with Docker Compose:**
```bash
docker compose up --build
# Functions: http://localhost:7071
# Azurite: http://localhost:10000
```

**Code Reference:** [README.md, lines 39-112](file:///workspaces/dci-wiki/quoting-agent-solution/README.md#L39-L112)

---

## Deployment Architecture

### Container Deployment

**Dockerfile:** Multi-stage build targeting Azure Container Apps or Azure Functions Premium

**Target Platform:** Azure Container Apps with Azure Functions runtime

**Required Secrets:**
- Azure OpenAI credentials
- Storage account connection strings
- SQL connection string
- Application Insights connection string

**Scaling Configuration:**
- Event-driven scaling based on blob creation events
- Durable Functions state stored in Azure Storage
- Stateless function execution (supports horizontal scaling)

**Code Reference:** [README.md, lines 115-119](file:///workspaces/dci-wiki/quoting-agent-solution/README.md#L115-L119)

### Event Grid Integration

**Topic Subscription:**
- **Event Type:** `Microsoft.Storage.BlobCreated`
- **Filter:** Container path (e.g., `/blobServices/default/containers/quotes/`)
- **Endpoint:** Function app Event Grid trigger URL

**Automatic Processing Flow:**
1. User uploads `{QUOTEID}-{CUSTOMERID}.pdf` to blob container
2. Event Grid fires BlobCreated event
3. EventGridQuoteStarter function receives event and starts orchestration
4. Orchestration coordinates all processing activities
5. Results persisted to SQL database with version tracking

**Code Reference:** [EventGridQuoteStarter.cs, lines 20-70](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Triggers/EventGridQuoteStarter.cs#L20-L70), [README.md, lines 90-92](file:///workspaces/dci-wiki/quoting-agent-solution/README.md#L90-L92)

---

## API Endpoints

### Core Orchestration

**POST** `/api/QuoteProcessingOrchestration_HttpStart`
**Auth:** Anonymous (configure auth in production)
**Body:**
```json
{
  "blobUrl": "https://mystorage.blob.core.windows.net/quotes/12345-67890.pdf",
  "fileName": "12345-67890.pdf",
  "quoteId": "12345",
  "customerId": "67890",
  "metadata": {
    "source": "postman"
  }
}
```

**Response:** 202 Accepted with management URLs (statusQueryGetUri, terminatePostUri)

**Code Reference:** [QuoteProcessingOrchestration.cs, lines 174-211](file:///workspaces/dci-wiki/quoting-agent-solution/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs#L174-L211), [README.md, lines 70-88](file:///workspaces/dci-wiki/quoting-agent-solution/README.md#L70-L88)

### Add-On Management

**POST** `/api/quotes/{quoteId:int}/lines/{quoteLineId:int}/addons`
Create single add-on attribute with optional quantity/dimensions

**GET** `/api/quotes/{quoteId:int}/lines/{quoteLineId:int}/addons`
Retrieve all add-ons for a line

**PUT** `/api/quotes/{quoteId:int}/lines/{quoteLineId:int}/addons/{attributeId:int}`
Update add-on attribute

**DELETE** `/api/quotes/{quoteId:int}/lines/{quoteLineId:int}/addons/{attributeId:int}`
Delete add-on (cascades to related quantity/height/width attributes)

**POST** `/api/quotes/{quoteId:int}/lines/{quoteLineId:int}/addons/batch`
Batch create multiple add-ons

**DELETE** `/api/quotes/{quoteId:int}/lines/{quoteLineId:int}/addons/batch`
Batch delete add-ons by attribute IDs

**Note:** Add-on operations do not trigger re-pricing. Use recalculate endpoint after modifications.

**Code Reference:** [README.md, lines 122-187](file:///workspaces/dci-wiki/quoting-agent-solution/README.md#L122-L187)

### Additional Endpoints

**POST** `/api/quotes/{quoteId:int}/lines/{quoteLineId:int}/recalculate` — Recalculate pricing for modified line
**POST** `/api/quotes/{quoteId:int}/lines` — Create blank quote line
**DELETE** `/api/quotes/{quoteId:int}/lines/{quoteLineId:int}` — Delete quote line
**DELETE** `/api/quotes/{quoteId:int}/lines/batch` — Batch delete lines

---

## Testing

### Pricing Unit Tests

**Test Project:** `tests/DCIQuotingAgent.Data.Tests/`

**Run Pricing Tests:**
```bash
dotnet test tests/DCIQuotingAgent.Data.Tests/DCIQuotingAgent.Data.Tests.csproj --filter "category=pricing"
```

Tests use **xUnit + EFCore InMemory** provider with seeded price data.

**Code Reference:** [README.md, lines 48-52](file:///workspaces/dci-wiki/quoting-agent-solution/README.md#L48-L52)

### Integration Testing

**Manual Trigger:** Use HTTP endpoint with Postman or curl
**Event Grid Simulation:** Upload test PDF to configured blob container
**Status Monitoring:** Poll statusQueryGetUri or query SQL database directly

---

## Related Documentation

- [DCI Quoting Agent — Architecture](/03_Technical_Documentation/02_Quoting_Agent/02_Architecture.md) — Detailed component architecture, data flow, and integration patterns
- [DCI Quoting Agent — Codebase Overview](/03_Technical_Documentation/02_Quoting_Agent/03_Codebase_Overview.md) — Project structure and module responsibilities
- [DCI Quoting Agent — API Documentation](/03_Technical_Documentation/02_Quoting_Agent/04_API_Documentation.md) — Complete API reference with request/response schemas
- [DCI Quoting Agent — Data Processing](/03_Technical_Documentation/02_Quoting_Agent/05_Data_Processing.md) — Extraction, validation, and persistence details

---

**Last Updated:** 2025-10-07
**Codebase Snapshot:** [quoting-agent-solution @ main](file:///workspaces/dci-wiki/quoting-agent-solution)

---

Generated with Claude Code

Co-Authored-By: Claude &lt;noreply@anthropic.com&gt;
