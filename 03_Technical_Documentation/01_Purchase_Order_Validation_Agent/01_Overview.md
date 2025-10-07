---
title: "Purchase Order Solution - Overview"
owner: "Crowe AI Delivery Team"
last_updated: "2025-10-06"
classification: "Internal - Confidential"
tags: ["purchase-order", "technical", "overview", "document-processing"]
status: "Draft"
reviewer: "TBD"
completion: 85
code_reference:
  repo: "purchase-order-solution"
  branch: "main"
  files: ["/DCIOrderEntryAgent/Program.cs", "/DCIOrderEntryAgent/Controllers/DocumentExtractionController.cs"]
---

# Purchase Order Solution - Overview

## Purpose

The **DCI Order Entry Agent** (Purchase Order Solution) is an intelligent document processing system designed to automate the extraction and validation of order information from construction documents. The system leverages AI-powered document processing to extract structured data from PDF files containing door and frame specifications, reducing manual data entry effort and improving accuracy.

## Context

This solution is a critical component of the DCI AI Automation Project, serving as the primary interface for processing incoming purchase orders. It operates as a containerized ASP.NET Core API application deployed on Azure Container Apps, integrating with:

- **DriveWorks system** - for downstream order processing
- **Azure Blob Storage** - for document persistence
- **Azure SQL Database** - for structured data storage
- **OpenAI API** - for AI-powered document classification and extraction
- **Email services** - for notification delivery

The solution is part of a broader automation initiative aimed at streamlining the order entry workflow for construction hardware specifications.

## Implementation

### Technology Stack

| Component | Technology |
|-----------|------------|
| Framework | .NET 8 |
| API Framework | ASP.NET Core Web API |
| Database | SQL Server / Azure SQL Database |
| ORM | Entity Framework Core |
| AI Integration | OpenAI API (GPT-4) |
| Containerization | Docker |
| Cloud Platform | Azure Container Apps |
| Documentation | Swagger/OpenAPI |

### Key Features

- **AI-Powered Document Processing**: Automatic classification and extraction of order data from PDF documents
- **Multi-Page Document Support**: Handles complex documents with multiple door and frame specifications
- **Intelligent Page Classification**: LLM-based classification of page types (doors, frames, summary pages)
- **Automated Vetting**: Built-in validation and quality checking of extracted data
- **Background Processing**: Asynchronous task queue for efficient document processing
- **RESTful API**: Standard HTTP endpoints for document upload and status retrieval
- **Email Notifications**: Automated alerts for processing completion and validation results
- **Comprehensive Logging**: Structured logging for monitoring and troubleshooting

### Core Capabilities

1. **Document Upload and Processing**
   - Support for direct file uploads (multipart/form-data) and base64-encoded documents
   - Maximum file size: 100MB
   - Embedded PDF detection and extraction
   - Automatic purchase order creation and linking

2. **AI-Based Data Extraction**
   - Page-by-page document analysis
   - Dynamic prompt selection based on page classification
   - Structured JSON extraction using predefined schemas
   - Support for various door types: Single, Pair, Dutch, Bifold
   - Support for various frame types: Three-Side, Flush, Knock-Down, Split

3. **Validation and Vetting**
   - Individual page vetting for data quality
   - Assembly-level cross-page validation
   - Business rule compliance checking
   - Categorized vetting results (Errors, Warnings, Info, Success)

4. **Integration Points**
   - DriveWorks database integration for reference data
   - Azure Blob Storage for document archival
   - Email service for stakeholder notifications

## Dependencies

### External Services
- **OpenAI API** - Required for document classification and data extraction
- **Azure Blob Storage** - Required for document persistence
- **Azure SQL Database** - Required for data storage and retrieval
- **SMTP Server** - Required for email notifications

### Internal Dependencies
- **DriveWorks System** - Provides reference data for validation

### Required Environment Variables
```
ConnectionStrings__DefaultConnection
OPENAI_API_KEY
OPENAI_API_ENDPOINT
ASPNETCORE_ENVIRONMENT
ApplicationInsights__ConnectionString (optional)
```

## Testing

### Test Framework
- **xUnit** - Primary testing framework
- **Docker-based testing** - Ensures consistent test environments

### Test Execution
Tests are run in Docker containers that replicate the production environment:

```bash
docker-compose up test --build
```

### CI/CD Integration
- Automated test execution on every pull request
- Test results published to Azure DevOps
- Pipeline fails if tests fail, preventing deployment of broken code

### Test Coverage Areas
- Document processing pipeline
- Data extraction accuracy
- Vetting logic validation
- API endpoint functionality
- Repository operations

## Maintenance Notes

### Known Limitations
- Maximum document size: 100MB
- Processing time varies with document complexity and page count
- OpenAI API rate limits may affect throughput during high-volume periods

### Performance Metrics
- Average processing time: 30-60 seconds per document (varies by page count)
- Supports concurrent document processing via background task queue
- Resource usage scales with document volume

### Future Enhancements
- Enhanced error recovery and retry mechanisms
- Support for additional document formats beyond PDF
- Improved prompt engineering for higher extraction accuracy
- Real-time progress tracking for long-running jobs
- Advanced analytics and reporting dashboard

### Technical Debt
- Embedded PDF processing logic requires refactoring for better maintainability
- Prompt templates need versioning system for easier management
- Additional unit test coverage needed for interpretation services

## References

### Related Wiki Pages
- [Architecture](./02_Architecture.md) - Detailed architectural overview
- [Codebase Overview](./03_Codebase_Overview.md) - Detailed codebase structure
- [API Documentation](./04_API_Documentation.md) - REST API reference
- [Data Processing](./05_Data_Processing.md) - Document processing pipeline details
- [Process Flow](./06_Process_Flow.md) - Process flow diagrams

### Source Code References
- Main application: `/purchase-order-solution/DCIOrderEntryAgent/`
- API controllers: `/purchase-order-solution/DCIOrderEntryAgent/Controllers/`
- Services: `/purchase-order-solution/DCIOrderEntryAgent/Services/`
- Repository: https://dev.azure.com/DCICloud/AI%20-%20MVP/_git/ai-mvp

### External Documentation
- [Azure Container Apps Documentation](https://docs.microsoft.com/en-us/azure/container-apps/)
- [OpenAI API Documentation](https://platform.openai.com/docs/)
- [Entity Framework Core Documentation](https://docs.microsoft.com/en-us/ef/core/)

---

> **Note:** This documentation is generated from source references in the purchase-order-solution repository.
> For implementation changes, modify the code repository directly.
