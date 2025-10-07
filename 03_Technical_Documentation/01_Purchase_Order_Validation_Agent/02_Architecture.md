---
title: "Purchase Order Solution - Architecture"
owner: "Crowe AI Delivery Team"
last_updated: "2025-10-06"
classification: "Internal - Confidential"
tags: ["purchase-order", "architecture", "technical", "system-design"]
status: "Draft"
reviewer: "TBD"
completion: 80
code_reference:
  repo: "purchase-order-solution"
  branch: "main"
  files: ["/DCIOrderEntryAgent/Program.cs", "/DCIOrderEntryAgent/Services/", "/DCIOrderEntryAgent/Data/"]
---

# Purchase Order Solution - Architecture

## Purpose

This document provides a detailed architectural overview of the Purchase Order Solution (DCI Order Entry Agent), describing the system components, service layers, data flow, and integration patterns used to process construction order documents.

## Context

The Purchase Order Solution follows a layered architecture pattern, implementing separation of concerns through well-defined service boundaries. The system is designed to handle asynchronous document processing with resilience, scalability, and maintainability as core principles.

## System Architecture Overview

### High-Level Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         API Layer                                │
│  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────┐ │
│  │  Document        │  │   Checking       │  │   Vetting     │ │
│  │  Extraction      │  │   Controller     │  │ Recalculation │ │
│  │  Controller      │  │                  │  │   Controller  │ │
│  └──────────────────┘  └──────────────────┘  └───────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                      Service Layer                               │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │  Extraction  │  │   Vetting    │  │   Interpretation     │  │
│  │   Services   │  │   Services   │  │     Services         │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐  │
│  │   Checking   │  │    Email     │  │      Storage         │  │
│  │   Services   │  │   Services   │  │     Services         │  │
│  └──────────────┘  └──────────────┘  └──────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │          Background Processing Queue                      │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                    Data Access Layer                             │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │              Repository Pattern                           │  │
│  │  - PurchaseOrderRepository                                │  │
│  │  - ExtractionJobRepository                                │  │
│  │  - LineDetailRepository                                   │  │
│  │  - EmailRepository                                        │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                  External Integrations                           │
│  ┌─────────────┐  ┌─────────────┐  ┌──────────┐  ┌──────────┐ │
│  │  OpenAI API │  │  Azure Blob │  │  Azure   │  │DriveWorks│ │
│  │             │  │   Storage   │  │   SQL    │  │    DB    │ │
│  └─────────────┘  └─────────────┘  └──────────┘  └──────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

## Implementation

### Code Structure

```
DCIOrderEntryAgent/
├── Controllers/                    # API Controllers (API Layer)
│   ├── DocumentExtractionController.cs
│   ├── CheckingController.cs
│   └── VettingRecalculationController.cs
│
├── Services/                       # Business Logic Layer
│   ├── BackgroudProcessing/        # Async task queue
│   ├── Extraction/                 # Document processing
│   │   ├── Interfaces/
│   │   ├── Implementations/
│   │   └── Models/
│   ├── Vetting/                    # Validation services
│   │   ├── Interfaces/
│   │   └── Implementations/
│   │       ├── DoorTypeVetting/
│   │       └── FrameTypeVetting/
│   ├── Interpretation/             # Data interpretation
│   │   ├── Interfaces/
│   │   └── Implementations/
│   ├── Checking/                   # Order checking
│   │   ├── Interfaces/
│   │   ├── Implementations/
│   │   └── Helpers/
│   ├── Email/                      # Email notifications
│   │   ├── Interfaces/
│   │   └── Implementations/
│   └── Storage/                    # Blob storage
│       └── Interfaces/
│
├── Repositories/                   # Data Access Layer
│   ├── Interfaces/
│   │   ├── IGenericRepository.cs
│   │   ├── IPurchaseOrderRepository.cs
│   │   ├── IExtractionJobRepository.cs
│   │   ├── IPurchaseOrderLineDetailRepository.cs
│   │   ├── IEmailRepository.cs
│   │   └── IFeedbackRepository.cs
│   └── Implementations/
│
├── Data/                          # Database Contexts
│   ├── OrderEntryDBContext.cs     # Main application DB
│   └── DriveWorksDBContext.cs     # DriveWorks integration DB
│
├── Models/                        # Data Models
│   ├── Domain/                    # Domain entities
│   ├── OrderEntry/                # Order entry DTOs
│   ├── Extraction/                # Extraction models
│   ├── Vetting/                   # Vetting models
│   ├── Checking/                  # Checking models
│   ├── Email/                     # Email models
│   └── DriveWorks/                # DriveWorks integration models
│
├── Prompts/                       # AI Prompt Templates
│   ├── SingleDoor.prompty
│   ├── PairDoor.prompty
│   ├── ThreeSideFrame.prompty
│   └── [various frame/door prompts]
│
├── Utilities/                     # Helper Classes
│   └── JsonSchemaGenerator.cs
│
└── Program.cs                     # Application Entry Point
```

### Core Components

#### 1. API Layer

**Controllers** handle HTTP requests and coordinate service operations:

- **DocumentExtractionController** (`/api/DocumentExtraction`)
  - Handles document upload (multipart/form-data and base64)
  - Queues extraction jobs for background processing
  - Provides job status retrieval endpoints
  - Reference: `purchase-order-solution/DCIOrderEntryAgent/Controllers/DocumentExtractionController.cs`

- **CheckingController** (`/api/Checking`)
  - Processes order checking against DriveWorks data
  - Retrieves checking results for purchase orders
  - Provides line-item level checking details

- **VettingRecalculationController** (`/api/VettingRecalculation`)
  - Triggers re-vetting of existing purchase orders
  - Recalculates validation results after rule changes

#### 2. Service Layer

**Extraction Services** - Document processing and AI integration:
- `IDocumentProcessor` - Orchestrates entire extraction pipeline
- `IPageExtractor` - Extracts PDF pages as images
- `IPageClassifier` - AI-based page type classification
- `IPageDataExtractor` - LLM-based data extraction using dynamic prompts
- `ILlmService` - OpenAI API integration wrapper

**Vetting Services** - Data validation and quality assurance:
- `IVettingService` - Individual page vetting coordination (`Services/Vetting/Implementations/VettingService.cs`)
- `IAssemblyVettingService` - Cross-page assembly validation (`Services/Vetting/Implementations/AssemblyVettingService.cs`)
- Door-specific vetters: `SingleDoorVettingStrategy`, `PairDoorVettingStrategy`, `DutchDoorVettingStrategy`, `LeadLinedDoorVettingStrategy`, `BulletResistantDoorVettingStrategy`, `STCDoorVettingStrategy`
- Frame-specific vetters: `ThreeSideFrameVettingStrategy`, `FourSidedFrameVettingStrategy`, `FlushFrameVettingStrategy`, `PocketFrameVettingStrategy`, `BorrowedLiteFrameVettingStrategy`, `ThreeSideDoubleEgressFrameVettingStrategy`, `DutchDoorFrameVettingStrategy`, `STCFrameVettingStrategy`, `ThreeSideLeadLinedFrameVettingStrategy`, `ThreeSideFrameBulletResistantSingleVettingStrategy`, `BorrowedLiteLeadLinedFrameVettingStrategy`, `ThreeSideWithSideliteFrameVettingStrategy`, `ThreeSideWithTransomFrameVettingStrategy`, `ThreeSideWithSideliteAndTransomFrameVettingStrategy`

**Interpretation Services** - Hardware data interpretation:
- `IDoorInterpretationService` - Single door hardware interpretation
- `IPairDoorInterpretationService` - Pair door hardware interpretation
- `IDutchDoorInterpretationService` - Dutch door hardware interpretation
- `IFramePageInterpretationService` - Frame hardware interpretation

**Checking Services** - Order validation against DriveWorks:
- `ICheckingService` - Main checking orchestration (`Services/Checking/Implementations/CheckingService.cs`)
- Helper: `CutoutContextHelper` - Assists with cutout context validation

**Background Processing**:
- `IBackgroundTaskQueue` - Task queue for async operations (`Services/BackgroudProcessing/BackgroundTaskQueue.cs`)
- `QueuedHostedService` - Hosted service for processing queued tasks (`Services/BackgroudProcessing/QueuedHostedService.cs`)

**Email Services**:
- `IEmailService` - Email generation and delivery (`Services/Email/Implementations/EmailService.cs`)

**Storage Services**:
- `IBlobStorageService` - Azure Blob Storage integration for document persistence (`Services/Storage/BlobStorageService.cs`)

#### 3. Data Access Layer

**Repository Pattern Implementation**:
- `IGenericRepository<T>` - Base repository with CRUD operations
- `IPurchaseOrderRepository` - Purchase order data operations
- `IOrderEntryExtractionJobRepository` - Extraction job tracking
- `IPurchaseOrderLineDetailRepository` - Line item details
- `IEmailRepository` - Email tracking and storage
- `IFeedbackRepository` - User feedback management

**Database Contexts**:
- `OrderEntryDBContext` - Main application database (EF Core)
- `DriveWorksDBContext` - DriveWorks integration database (read-only)

## Dependencies

### External Services
- **OpenAI API** - GPT-4 for document classification and extraction
- **Azure Blob Storage** - Document file storage
- **Azure SQL Database** - Structured data persistence
- **DriveWorks SQL Database** - Reference data for validation

### Internal Service Dependencies
```
Controllers → Services → Repositories → Database Contexts
     ↓
Background Queue → Services (scoped)
```

### Key NuGet Packages
- `Microsoft.EntityFrameworkCore` - ORM
- `Azure.Storage.Blobs` - Blob storage client
- `Azure.AI.OpenAI` - OpenAI integration
- `Swashbuckle.AspNetCore` - API documentation

## Testing

### Test Architecture
- **Test Project**: `DCIOrderEntryAgent.Tests`
- **Framework**: xUnit
- **Mocking**: Moq (implied by standard .NET testing)
- **Docker Integration**: Tests run in containerized environment via `Dockerfile.test`

### Testable Components
- Extraction pipeline services
- Vetting strategies
- Interpretation services
- Repository implementations
- Controller endpoints

## Maintenance Notes

### Architectural Patterns Used
- **Repository Pattern** - Data access abstraction
- **Strategy Pattern** - Vetting and interpretation services
- **Dependency Injection** - All services use constructor injection
- **Background Queue Pattern** - Async document processing
- **Factory Pattern** - Dynamic prompt selection

### Scalability Considerations
- Background processing allows horizontal scaling
- Repository pattern enables database optimization
- Service boundaries support microservices migration
- Stateless API design supports load balancing

### Performance Characteristics
- **API Response Time**: < 200ms for upload/queue operations
- **Document Processing**: 30-60 seconds per document (async)
- **Concurrent Processing**: Configurable task queue limit
- **Database Connection Pooling**: EF Core default pooling

### Known Technical Debt
- Prompt templates embedded in filesystem, need configuration management
- Some service dependencies could be further decoupled
- Error handling strategy needs standardization across services
- Test coverage needs expansion in interpretation services

## References

### Related Wiki Pages
- [Overview](./01_Overview.md) - Solution overview
- [Codebase Overview](./03_Codebase_Overview.md) - Detailed codebase structure
- [API Documentation](./04_API_Documentation.md) - REST API reference
- [Data Processing](./05_Data_Processing.md) - Processing pipeline details
- [Process Flow](./06_Process_Flow.md) - Process flow diagrams

### Source Code References
- Controllers: `purchase-order-solution/DCIOrderEntryAgent/Controllers/`
- Services: `purchase-order-solution/DCIOrderEntryAgent/Services/`
- Repositories: `purchase-order-solution/DCIOrderEntryAgent/Repositories/`
- Models: `purchase-order-solution/DCIOrderEntryAgent/Models/`

### Architecture Documentation
- Development Guide: `purchase-order-solution/development-guide.md`
- README: `purchase-order-solution/README.md`

---

> **Note:** This documentation is generated from source references in the purchase-order-solution repository.
> For implementation changes, modify the code repository directly.
