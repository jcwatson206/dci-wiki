---
title: "Purchase Order Validation Agent - Codebase Overview"
owner: "Crowe AI Team"
last_updated: "2025-10-07"
classification: "Internal - Confidential"
tags: ["purchase-order", "codebase", "architecture", "services", "models"]
status: "Published"
reviewer: "TBD"
completion: 100
code_reference:
  repo: "purchase-order-solution"
  branch: "main"
  last_synced: "2025-10-07"
---

# Purchase Order Validation Agent - Codebase Overview

> **Note:** This documentation is generated from source references.
> Do not edit or commit code changes here.
> For implementation changes, modify the code repository directly.

## Purpose

This document provides a comprehensive technical overview of the Purchase Order Validation Agent codebase, detailing the services, data models, and data flow within the system. This agent automates the extraction and validation of door and frame specifications from construction purchase order PDFs.

## Context

The Purchase Order Validation Agent is a .NET 8 web API application that processes PDF documents containing door and frame specifications. It leverages AI-powered extraction, multi-stage vetting, and automated validation to transform unstructured PDF data into structured, verified purchase order line items ready for downstream manufacturing systems.

---

## System Architecture

### Technology Stack

- **Framework**: .NET 8 (ASP.NET Core Web API)
- **Database**: SQL Server (dual-context: OrderEntry + DriveWorks integration)
- **ORM**: Entity Framework Core with Code-First migrations
- **AI Services**: Azure OpenAI (GPT-4), Azure Document Intelligence
- **Storage**: Azure Blob Storage for document retention
- **Containerization**: Docker with multi-stage builds
- **CI/CD**: Azure DevOps Pipelines with automated testing
- **API Documentation**: Swagger/OpenAPI

### Core Architectural Patterns

1. **Repository Pattern**: Data access abstraction via `IRepository<T>` interfaces
2. **Strategy Pattern**: Page-specific extraction and vetting strategies
3. **Factory Pattern**: Dynamic field mapper selection based on page type
4. **Dependency Injection**: Constructor-based DI throughout (`Program.cs:67-174`)
5. **Background Processing**: Async task queue for long-running document processing

---

## Service Layer Architecture

### 1. Extraction Services (`Services/Extraction/`)

#### **Document Processing Pipeline**

**IDocumentProcessor** (`DocumentProcessor.cs`)
**Purpose**: Orchestrates the end-to-end document extraction workflow
**Key Responsibilities**:
- PDF page extraction and classification
- Page-type-specific data extraction via LLM or Document Intelligence
- Embedded PDF detection and extraction
- Coordination of extraction strategy selection

**Process Flow**:
```
PDF Upload → Page Extraction → Page Classification → Data Extraction → Structured Output
```

#### **Page Extraction**

**IPageExtractor** (`PdfPageExtractor.cs`)
**Responsibilities**:
- Splits multi-page PDFs into individual images (PNG format)
- Handles PDF rendering with configurable DPI
- Temporary file management for page images

#### **Page Classification**

**IPageClassifier** (`LlmPageClassifier.cs`)
**Purpose**: Identifies page type using GPT-4 vision capabilities
**Classifications**:
- Summary (order header information)
- Door types: Single, Pair, Dutch, Lead-Lined, Bullet-Resistant, STC-rated
- Frame types: Three-Side, Four-Side, Borrowed Lite, Pocket, Flush, Double Egress
- Frame variants: With Sidelight, Transom, or both
- Unsupported page types

**Key Feature**: Uses few-shot prompting with visual examples to achieve high classification accuracy

#### **Data Extraction Services**

**IPageDataExtractor** (`LlmPageDataExtractor.cs`)
**Primary Extraction Method**: Uses Azure OpenAI GPT-4-vision with structured JSON schema extraction
**Key Features**:
- Dynamic prompt generation via `DynamicPromptBuilder`
- JSON schema-based response validation
- Field-level extraction with confidence scoring
- Supports 20+ page type variations

**IDocumentIntelligenceService** (`AzureDocumentIntelligenceService.cs`)
**Alternative Extraction Method**: Uses Azure Document Intelligence for form-based extraction
**Use Cases**:
- Highly structured, template-based documents
- Fields with consistent positioning
- Lower latency requirements

**ICombinedDocIntelService** (`CombinedDIService.cs`)
**Hybrid Approach**: Combines LLM and Document Intelligence
**Strategy**:
- Document Intelligence for structured field extraction
- LLM for validation, interpretation, and unstructured content

#### **Field Mapping**

**DocumentIntelligenceFieldMapperFactory**
**Purpose**: Selects appropriate field mapper based on page type
**Supported Mappers**:
- `StandardDoorFieldMapper`
- `DutchDoorFieldMapper`
- `StandardThreeSideFrameFieldMapper`
- `DoubleEgressFieldMapper`
- `PocketFrameFieldMapper`
- `BorrowedLiteFieldMapper`

Each mapper transforms Document Intelligence output into domain-specific models.

#### **Embedded PDF Processing**

**IEmbeddedPDFProcessor** (`EmbeddedPDFProcessor.cs`)
**Purpose**: Detects and extracts nested PDFs from email attachments or Word documents
**Process**:
1. Scans uploaded file for embedded PDFs
2. Extracts embedded content
3. Flattens to single PDF for downstream processing

---

### 2. Vetting Services (`Services/Vetting/`)

The vetting layer validates extracted data against business rules and manufacturing constraints.

#### **Vetting Service Hierarchy**

**IVettingService** (`VettingService.cs`)
**Purpose**: Entry point for all vetting operations
**Responsibilities**:
- Routes pages to appropriate vetting strategy
- Aggregates vetting results
- Manages vetting workflow

#### **Page-Level Vetting Strategies**

**IPageVettingStrategy** Interface
**Implementations**:
- `DoorVettingStrategy` - Delegates to door-type-specific strategies
- `FrameVettingStrategy` - Delegates to frame-type-specific strategies

#### **Door Vetting Strategies** (`Services/Vetting/Implementations/DoorTypeVetting/`)

Each door type has a dedicated vetting strategy:

1. **SingleDoorVettingStrategy**
   - Validates door dimensions (width, height, thickness)
   - Verifies hardware compatibility
   - Checks material and finish specifications

2. **PairDoorVettingStrategy**
   - Validates paired door dimensions match
   - Verifies active/inactive leaf configuration
   - Checks astragal and coordinator requirements

3. **DutchDoorVettingStrategy**
   - Validates split dimensions (upper/lower ratio)
   - Verifies shelf configuration
   - Checks Dutch door hardware compatibility

4. **LeadLinedDoorVettingStrategy**
   - Validates lead lining thickness and coverage
   - Verifies frame compatibility
   - Checks radiation shielding requirements

5. **BulletResistantDoorVettingStrategy**
   - Validates UL 752 rating compliance
   - Verifies thickness and weight constraints
   - Checks ballistic rating compatibility

6. **STCDoorVettingStrategy**
   - Validates STC (Sound Transmission Class) rating
   - Verifies acoustic seal requirements
   - Checks door/frame/hardware compatibility for sound rating

#### **Frame Vetting Strategies** (`Services/Vetting/Implementations/FrameTypeVetting/`)

Frame strategies validate frame specifications:

1. **ThreeSideFrameVettingStrategy**
   - Validates rabbet dimensions
   - Checks frame profile and gauge
   - Verifies anchor and strike preparation

2. **FourSidedFrameVettingStrategy**
   - Adds validation for head/threshold integration

3. **BorrowedLiteFrameVettingStrategy**
   - Validates glazing pocket dimensions
   - Checks glass type and thickness compatibility

4. **PocketFrameVettingStrategy**
   - Validates pocket depth and clearances
   - Checks hardware compatibility for pocket doors

5. **FlushFrameVettingStrategy**
   - Validates flush frame profile requirements
   - Checks wall thickness compatibility

6. **ThreeSideDoubleEgressFrameVettingStrategy**
   - Validates double egress configuration
   - Checks clearance and hardware coordination

7. **Specialized Frame Strategies**:
   - `ThreeSideLeadLinedFrameVettingStrategy`
   - `ThreeSideFrameBulletResistantVettingStrategy`
   - `ThreeSideWithSideliteFrameVettingStrategy`
   - `ThreeSideWithTransomFrameVettingStrategy`
   - `ThreeSideWithSideliteAndTransomFrameVettingStrategy`

#### **Cross-Page and Assembly Vetting**

**IAssemblyVettingService** (`AssemblyVettingService.cs`)
**Purpose**: Validates relationships across multiple pages
**Validations**:
- Door-to-frame compatibility
- Hardware compatibility with door/frame combinations
- Matching dimensions across paired items
- Complete assembly verification (all required components present)

**Note**: `ICrossPageVettingService` and `IVettingResultStorageService` are defined as interfaces but currently commented out in `Program.cs` (lines 146-147) and not actively used in the current implementation.

---

### 3. Checking Services (`Services/Checking/`)

**ICheckingService** (`CheckingService.cs`)
**Purpose**: Applies business rule validations beyond basic vetting
**Responsibilities**:
- Validates against customer-specific rules
- Checks inventory availability
- Verifies pricing and lead time rules
- Applies regulatory compliance checks

**Difference from Vetting**: Vetting validates technical specifications; Checking validates business constraints and readiness for order entry.

---

### 4. Interpretation Services (`Services/Interpretation/`)

These services handle matching and interpretation of extracted data:

**IDoorInterpretationService** (`DoorInterpretationService.cs`)
**Purpose**: Interprets door specifications and maps to product catalog

**IFrameInterpretationService** (`FrameInterpretationService.cs`)
**Purpose**: Interprets frame specifications and maps to catalog

**IFramePageInterpretationService** (`FramePageInterpretationService.cs`)
**Purpose**: Specialized frame page interpretation logic

**IPairDoorInterpretationService** (`PairDoorInterpretationService.cs`)
**Purpose**: Handles paired door interpretation and matching logic

**IDutchDoorInterpretationService** (`DutchDoorInterpretationService.cs`)
**Purpose**: Interprets Dutch door configuration specifications

**IDoorMatchDetectionService** (`DoorMatchDetectionService.cs`)
**Purpose**: Detects door-to-frame matches across pages
**Logic**: Uses fuzzy matching on mark numbers, dimensions, and page proximity

**IDoorMatchGenerationService** (`DoorMatchGenerationService.cs`)
**Purpose**: Generates match recommendations when exact matches aren't found
**Strategy**: Uses similarity scoring across multiple attributes

---

### 5. Storage Services (`Services/Storage/`)

**IBlobStorageService** (`BlobStorageService.cs`)
**Purpose**: Manages document storage in Azure Blob Storage
**Operations**:
- Upload processed PDFs
- Retrieve documents for reprocessing
- Manage document retention lifecycle
- Generate SAS tokens for secure access

**Storage Structure**:
```
- Container: extracted-pdfs
  - {PurchaseOrderID}/{filename}-{timestamp}.pdf
- Container: vetting-reports
  - {JobID}/vetting-results.json
```

---

### 6. Email Services (`Services/Email/`)

**IEmailService** (`EmailService.cs`)
**Purpose**: Generates and sends email notifications
**Capabilities**:
- Vetting results email generation
- HTML email templating
- Attachment handling for reports
- Multi-recipient distribution

**Email Triggers**:
- Extraction job completion
- Vetting errors exceeding threshold
- Manual review required
- Order ready for entry

---

### 7. Background Processing (`Services/BackgroundProcessing/`)

**IBackgroundTaskQueue** (`BackgroundTaskQueue.cs`)
**Purpose**: Thread-safe task queue for async processing
**Configuration**: Max queue capacity of 100 tasks (`Program.cs:99`)

**QueuedHostedService** (`QueuedHostedService.cs`)
**Purpose**: Hosted service that processes queued background tasks
**Lifecycle**: Long-running service that dequeues and executes tasks

**Usage Pattern**:
```csharp
_taskQueue.QueueBackgroundWorkItem(async (serviceProvider, cancellationToken) => {
    // Long-running work here
});
```

Used for:
- Document processing workflow
- Vetting execution
- Email generation
- Report compilation

---

## Data Model Architecture

### Database Contexts

**OrderEntryDBContext** (`Data/OrderEntryDBContext.cs`)
**Purpose**: Primary application database
**Entities**:
- Purchase order management
- Extraction jobs
- Vetting results
- Customer and project data

**DriveWorksDBContext** (`Data/DriveWorksDBContext.cs`)
**Purpose**: Read-only integration with DriveWorks CAD automation system
**Entities**:
- DriveWorks specifications
- Customer configurations
- Hardware catalogs
- Order details

### Core Domain Models

#### **Purchase Order Entities** (`Models/OrderEntry/`)

**PurchaseOrder**
**Purpose**: Represents a purchase order document
**Key Fields**:
- `PurchaseOrderID` (PK, int)
- `DriveworksPOID` (string) - External system reference
- `CustomerID` (int, FK)
- `OrderNumber` (string)
- `POFileName` (string)
- `PurchaseOrderStatus` (string) - Pending, Processing, Ready, Failed, Not Supported
- `CreatedOn`, `UpdatedOn` (DateTime)

**PurchaseOrderLineDetail**
**Purpose**: Individual line items extracted from purchase order
**Key Fields**:
- `LineID` (PK, int)
- `PurchaseOrderID` (FK, int)
- `PageNumber` (int)
- `LineNumber` (int)
- `ProductType` (string) - Door, Frame, Hardware
- `ProductSubType` (string) - Specific door/frame type
- `ExtractedData` (JSON) - Full extracted field values
- `VettingResults` (JSON) - Vetting messages and status
- `Status` (string) - Pending, Validated, Error

**ExtractionJob**
**Purpose**: Tracks document extraction job lifecycle
**Key Fields**:
- `ExtractionID` (PK, int)
- `JobID` (Guid) - Unique job identifier
- `PurchaseOrderID` (FK, int, nullable)
- `JobStatus` (enum) - Pending, Processing, Completed, Failed
- `CreatedOn`, `CompletedOn` (DateTime)
- `ErrorMessage` (string)

#### **Vetting Models** (`Models/Vetting/`)

**VettingResult**
**Purpose**: Aggregated vetting outcome for a page
**Structure**:
```csharp
{
    PageNumber: int,
    PageType: string,
    OverallStatus: VettingStatus, // Pass, Fail, Warning
    Messages: List<VettingMessage>,
    Timestamp: DateTime
}
```

**VettingMessage**
**Purpose**: Individual vetting finding
**Structure**:
```csharp
{
    Message: string,
    Type: VettingMessageType, // Error, Warning, Info, Success
    Field: string, // Optional - specific field reference
    RuleId: string // Optional - rule identifier
}
```

**CrossPageVettingResult**
**Purpose**: Results from cross-page validation
**Validations**:
- Door-frame compatibility
- Assembly completeness
- Dimensional consistency

#### **Extraction Models** (`Models/Domain/`)

**ExtractedPageDataBase** (abstract)
**Purpose**: Base class for all extracted page types
**Shared Properties**:
- `PageNumber` (int)
- `PageType` (enum)
- `ConfidenceScore` (double)
- `VettingResult` (VettingResult)

**Door Page Models**:
- `ExtractedSingleDoorPageData`
- `ExtractedPairDoorPageData`
- `ExtractedDutchDoorPageData`
- `ExtractedLeadLinedSingleDoorPageData`
- `ExtractedSingleDoorBulletResistantPageData`
- `ExtractedSingleSTCDoorPageData`

**Frame Page Models**:
- `ExtractedThreeSideFramePageData`
- `ExtractedFourSidedFramePageData`
- `ExtractedBorrowedLiteFramePageData`
- `ExtractedPocketFramePageData`
- `ExtractedFlushFramePageData`
- `ExtractedThreeSideDoubleEgressFramePageData`
- `ExtractedThreeSideLeadLinedFramePageData`
- `ExtractedThreeSideFrameBulletResistantData`
- `ExtractedThreeSideWithSideliteFramePageData`
- `ExtractedThreeSideWithTransomFramePageData`
- `ExtractedThreeSideWithSideliteAndTransomFramePageData`

**Summary Page Model**:
- `ExtractedSummaryPageData`

Each model contains:
- `ExtractedFields` property with page-type-specific fields
- Structured field definitions matching the prompty templates

#### **DriveWorks Integration Models** (`Models/DriveWorks/`)

**DriveWorksSpecification**
**Purpose**: Maps to DriveWorks specification table
**Fields**: Configuration parameters for CAD generation

**DriveWorksCustomer**
**Purpose**: Customer master data from DriveWorks

**DriveWorksHardware**
**Purpose**: Hardware catalog integration

**OrderConfiguration**
**Purpose**: Order-level configuration settings

---

## Data Flow

### End-to-End Processing Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│ 1. Document Upload (DocumentExtractionController)                  │
│    - Receives PDF via HTTP POST                                     │
│    - Checks for embedded PDFs                                       │
│    - Uploads to blob storage                                        │
│    - Creates PurchaseOrder and ExtractionJob records                │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 2. Background Task Queued                                           │
│    - Job queued to BackgroundTaskQueue                              │
│    - Immediate HTTP 200 response with JobID                         │
│    - Status updated to "Processing"                                 │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 3. Document Processing (IDocumentProcessor)                         │
│    a) Page Extraction (PdfPageExtractor)                            │
│       - Split PDF into individual page images                       │
│    b) Page Classification (LlmPageClassifier)                       │
│       - Identify page type for each page                            │
│    c) Data Extraction (LlmPageDataExtractor OR                      │
│                        AzureDocumentIntelligenceService)            │
│       - Extract structured data per page type                       │
│       - Apply field mapping via DocumentIntelligenceFieldMapper     │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 4. Vetting (IVettingService)                                        │
│    a) Page-Level Vetting                                            │
│       - Route to DoorVettingStrategy or FrameVettingStrategy        │
│       - Execute type-specific validation rules                      │
│       - Generate VettingResult per page                             │
│    b) Assembly Vetting (IAssemblyVettingService)                    │
│       - Cross-page door-frame compatibility                         │
│       - Assembly completeness checks                                │
│    c) Order Number Extraction                                       │
│       - Extract from Summary page or first door/frame page          │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 5. Data Persistence                                                 │
│    - Save PurchaseOrderLineDetail records (one per page)            │
│    - Store ExtractedData as JSON blob                               │
│    - Store VettingResults as JSON blob                              │
│    - Update PurchaseOrder.OrderNumber if extracted                  │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 6. Email Notification (IEmailService)                               │
│    - Generate HTML email with vetting summary                       │
│    - Include error/warning counts                                   │
│    - Attach vetting report if requested                             │
└─────────────────────────────────────────────────────────────────────┘
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────────┐
│ 7. Job Completion                                                   │
│    - Update ExtractionJob.JobStatus to "Completed"                  │
│    - Update PurchaseOrder.PurchaseOrderStatus to "Ready"            │
│    - Set ExtractionJob.CompletedOn timestamp                        │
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
Update ExtractionJob.JobStatus = "Failed"
    │
    ▼
Update PurchaseOrder.PurchaseOrderStatus = "Failed"
    │
    ▼
Store ErrorMessage in ExtractionJob
    │
    ▼
Send Error Notification Email (optional)
    │
    ▼
Clean up temporary files
```

### Status Lifecycle

**PurchaseOrder.PurchaseOrderStatus**:
```
Pending → Processing → Ready
                    └→ Failed
                    └→ Not Supported
```

**ExtractionJob.JobStatus**:
```
Pending → Processing → Completed
                    └→ Failed
```

**PurchaseOrderLineDetail.Status**:
```
Pending → Validated
       └→ Error
```

---

## Repository Layer

### Repository Interfaces (`Repositories/Interfaces/`)

**IPurchaseOrderRepository**
**Operations**:
- `AddAsync(PurchaseOrder po)`
- `UpdateAsync(PurchaseOrder po)`
- `FindByDriveWorksPOIDAndCustomerIDAsync(string driveWorksPOID, int customerID)`
- `UpdatePurchaseOrderStatusAsync(int poID, string status)`
- `UpdateOrderNumberAsync(int poID, string orderNumber)`

**IPurchaseOrderLineDetailRepository**
**Operations**:
- `SaveMultipleExtractedDataAsync(int poID, List<ExtractedPageDataBase> pages)`
- `SaveVettingResultsAsync(int lineID, string vettingJson)`
- `GetByPurchaseOrderIdAsync(int poID)`
- `UpdateLineStatusAsync(int lineID, string status)`

**IOrderEntryExtractionJobRepository**
**Operations**:
- `CreateJobWithPurchaseOrderAsync(string fileName, int poID)`
- `GetByJobIdAsync(Guid jobID)`
- `UpdateJobStatusAsync(int extractionID, string status, string errorMessage = null)`
- `CompleteJobAsync(int extractionID)`

---

## Controllers

### DocumentExtractionController (`Controllers/DocumentExtractionController.cs`)

**Endpoints**:

1. **POST `/api/DocumentExtraction`**
   - Accepts `IFormFile` (multipart/form-data)
   - Max size: 100 MB
   - Returns: `{ JobId: "guid" }`
   - Process: Queues background extraction task

2. **POST `/api/DocumentExtraction/base64`**
   - Accepts `{ Base64Data: string, FileName: string }`
   - Max size: 100 MB
   - Returns: `{ JobId: "guid" }`
   - Use case: Integration with email processing or web uploads

3. **GET `/api/DocumentExtraction/{jobId}`**
   - Returns job status:
     ```json
     {
       "JobID": "guid",
       "Status": "Processing|Completed|Failed",
       "CreatedAt": "timestamp",
       "CompletedAt": "timestamp",
       "ResultsAvailable": boolean
     }
     ```

### QuoteProcessingController (`Controllers/QuoteProcessingController.cs`)

**Purpose**: Manages quote/purchase order retrieval and updates

**Key Endpoints**:
- `GET /api/QuoteProcessing/{poID}` - Retrieve PO details
- `PUT /api/QuoteProcessing/{poID}` - Update PO status or data
- `GET /api/QuoteProcessing/{poID}/lines` - Get line items with vetting results

### CheckingController (`Controllers/CheckingController.cs`)

**Purpose**: Executes business rule checking operations

**Key Endpoints**:
- `POST /api/Checking/{poID}` - Run checking rules on a purchase order
- `GET /api/Checking/{poID}/results` - Retrieve checking results

### VettingRecalculationController (`Controllers/VettingRecalculationController.cs`)

**Purpose**: Allows re-running vetting after data corrections

**Key Endpoints**:
- `POST /api/VettingRecalculation/{lineID}` - Re-vet a single line item
- `POST /api/VettingRecalculation/purchaseorder/{poID}` - Re-vet entire PO

---

## Configuration and Startup

### Program.cs Configuration Highlights

**Database Configuration** (`Program.cs:78-83`):
- OrderEntryDBContext: SQL Server with EF Core
- DriveWorksDBContext: SQL Server (read-only integration)
- Automatic schema creation via `EnsureCreated()`

**Service Registration** (`Program.cs:86-158`):
- Scoped services for request-scoped operations
- Singleton for BackgroundTaskQueue
- Factory pattern for field mappers

**Middleware Pipeline** (`Program.cs:328-374`):
- Developer exception page (Development)
- HTTPS redirection
- CORS policy: AllowAll
- Request/response logging
- Swagger UI (Development only)

**Application Insights Integration** (`Program.cs:65`):
- Telemetry enabled for production monitoring

---

## Testing

### Test Structure (`DCIOrderEntryAgent.Tests/`)

**Test Categories**:
1. **Vetting Tests** (`Vetting/`)
   - `DoorVettingTests.cs` - Door vetting strategy tests
   - `FrameVettingTests.cs` - Frame vetting strategy tests
   - `CrossPageVettingTests.cs` - Assembly validation tests
   - Subdirectories for each door/frame type strategy

2. **Interpretation Tests** (`Interpretation/`)
   - `DoorMatchDetectionServiceTests.cs`
   - `DoorMatchGenerationServiceTests.cs`

**Test Infrastructure**:
- Docker-based test execution (`Dockerfile.test`)
- Test results output in TRX format
- Azure DevOps pipeline integration

**Running Tests Locally**:
```bash
docker-compose up test --build
```

---

## Deployment

### Docker Configuration

**Dockerfile** (Multi-stage build):
1. **Build stage**: Restore and compile .NET application
2. **Publish stage**: Create deployment artifacts
3. **Runtime stage**: Minimal runtime image with app

**Docker Compose** (`docker-compose.yml`):
- Application service
- SQL Server database service
- Shared network configuration

### Azure Container Apps Deployment

**Deployment Pipelines**:
- `Deployment/azure-pipelines-dev.yml`
- `Deployment/azure-pipelines-uat.yml`
- `Deployment/azure-pipelines-prod.yml`

**Pipeline Stages**:
1. **Build**: Compile, test, build Docker image
2. **Push**: Push to Azure Container Registry
3. **Deploy**: Update Container App with new image

**Environment Variables (Required)**:
- `ConnectionStrings__DefaultConnection`
- `ConnectionStrings__DriveWorksConnection`
- `OPENAI_API_KEY`
- `OPENAI_API_ENDPOINT`
- `AZURE_STORAGE_CONNECTION_STRING`
- `APPLICATIONINSIGHTS_CONNECTION_STRING`

---

## Key Design Decisions

### 1. Strategy Pattern for Vetting

**Rationale**: Each door/frame type has unique validation rules. Strategy pattern allows:
- Type-specific rule encapsulation
- Easy addition of new door/frame types
- Testability of individual strategies

### 2. Background Task Queue

**Rationale**: Document processing is long-running (30-120 seconds). Queue pattern allows:
- Immediate API response to clients
- Horizontal scaling without request timeouts
- Graceful handling of high request volumes

### 3. Dual Database Context

**Rationale**: Integration with external DriveWorks system requires:
- Read-only access to DriveWorks data
- Separate connection lifecycle management
- Isolation of application data from external system

### 4. JSON Storage for Extracted/Vetting Data

**Rationale**: Flexible schema for extracted fields:
- Each page type has different fields
- Vetting rules evolve over time
- Easier to version and migrate

**Trade-off**: Query performance vs. schema flexibility

### 5. Hybrid Extraction Approach

**Rationale**: Different documents benefit from different extraction methods:
- LLM excels at unstructured, variable layouts
- Document Intelligence excels at structured, template-based forms
- Combined approach maximizes accuracy across document varieties

---

## Performance Characteristics

### Typical Processing Times (Per Document)

- **Page Extraction**: 1-2 seconds per page
- **Page Classification**: 2-3 seconds per page (LLM call)
- **Data Extraction**: 5-10 seconds per page (LLM call)
- **Vetting**: 0.5-1 second per page (rule evaluation)
- **Total**: 30-60 seconds for 3-5 page document

### Scalability Considerations

- **Bottleneck**: Azure OpenAI API rate limits
- **Mitigation**: Request queuing, retry logic, exponential backoff
- **Horizontal Scaling**: Background queue allows multiple container instances
- **Database**: Connection pooling, indexed queries on JobID and PurchaseOrderID

---

## Maintenance Notes

### Common Troubleshooting

**Symptom**: Extraction job stuck in "Processing"
**Cause**: OpenAI API timeout or rate limit
**Resolution**: Check Application Insights logs, retry job manually

**Symptom**: Vetting fails with "No matching strategy"
**Cause**: New page type not registered in strategy factory
**Resolution**: Add new strategy and register in `Program.cs`

**Symptom**: Embedded PDF not extracted
**Cause**: Unsupported embedding format
**Resolution**: Check `IEmbeddedPDFProcessor` supported formats

### Adding New Page Types

1. Create new `ExtractedXXXPageData` model in `Models/Domain/`
2. Create new prompty template in `Prompts/`
3. Create new vetting strategy in `Services/Vetting/Implementations/`
4. Register strategy in `Program.cs` DI container
5. Update `IPageClassifier` to recognize new page type
6. Add unit tests in `DCIOrderEntryAgent.Tests/`

---

## Dependencies

### NuGet Packages (Key)
- `Microsoft.EntityFrameworkCore.SqlServer`
- `Azure.AI.OpenAI`
- `Azure.AI.FormRecognizer` (Document Intelligence)
- `Azure.Storage.Blobs`
- `Microsoft.ApplicationInsights.AspNetCore`
- `Swashbuckle.AspNetCore` (Swagger)

### External Services
- Azure OpenAI (GPT-4, GPT-4-vision)
- Azure Document Intelligence
- Azure Blob Storage
- Azure SQL Database
- Application Insights

---

## References

- [API Documentation](04_API_Documentation.md)
- [Process Flow Diagram](06_Process_Flow.md)
- [Architecture Overview](../../04_Solution_Architecture/00_Architecture_Overview.md)
- [Developer Onboarding](../09_Developer_Onboarding.md)
- [Vetting Test Documentation](../../purchase-order-solution/DCIOrderEntryAgent.Tests/Vetting/FrameVettingTestsDocumentation.md)
