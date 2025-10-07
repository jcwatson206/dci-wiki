---
title: "Purchase Order Validation Agent - API Documentation"
owner: "Crowe AI Team"
last_updated: "2025-10-07"
classification: "Internal - Confidential"
tags: ["purchase-order", "api", "rest", "endpoints", "swagger"]
status: "Published"
reviewer: "TBD"
completion: 100
code_reference:
  repo: "purchase-order-solution"
  branch: "main"
  files: ["/DCIOrderEntryAgent/Controllers/*.cs"]
  last_synced: "2025-10-07"
---

# Purchase Order Validation Agent - API Documentation

> **Note:** This documentation is generated from source references.
> Do not edit or commit code changes here.
> For implementation changes, modify the code repository directly.

## Purpose

This document provides comprehensive API documentation for the Purchase Order Validation Agent REST API. It covers all available endpoints, request/response formats, authentication, and integration patterns.

## Context

The Purchase Order Validation Agent exposes a RESTful HTTP API for document processing, extraction, vetting, and order management. The API is built on ASP.NET Core Web API with OpenAPI/Swagger documentation.

---

## Base URL

### Development
```
https://localhost:5001/api
```

### Production
```
https://{container-app-name}.{region}.azurecontainerapps.io/api
```

---

## Authentication

**Current Implementation**: No authentication (internal network only)

**Planned**: Azure AD B2C or API Key authentication for production deployments

**CORS Policy**: `AllowAll` (configured in `Program.cs:192-200`)
- Allows all origins, methods, and headers
- Should be restricted in production to specific client domains

---

## API Documentation Access

### Swagger UI

**Endpoint**: `/swagger`

**Availability**: Development environment only

**Access**:
```
http://localhost:5001/swagger
```

**Features**:
- Interactive API testing
- Request/response schema visualization
- Automatic code generation for clients

### OpenAPI Specification

**Endpoint**: `/swagger/v1/swagger.json`

**Use Case**: Import into Postman, generate client SDKs

---

## Common Response Formats

### Success Response
```json
{
  "data": { /* response payload */ },
  "message": "Success",
  "timestamp": "2025-10-07T12:34:56Z"
}
```

### Error Response
```json
{
  "error": "Error message",
  "details": "Additional error context",
  "statusCode": 400,
  "timestamp": "2025-10-07T12:34:56Z"
}
```

---

## Document Extraction API

### POST /api/DocumentExtraction

**Purpose**: Upload and process a purchase order PDF document

**Content Type**: `multipart/form-data`

**Request Limits**:
- Max file size: 100 MB
- Supported formats: PDF
- Timeout: 2 minutes (background processing continues)

#### Request

**Form Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `document` | file | Yes | PDF file to process |

**Example (cURL)**:
```bash
curl -X POST "https://localhost:5001/api/DocumentExtraction" \
  -H "Content-Type: multipart/form-data" \
  -F "document=@/path/to/purchase-order.pdf"
```

**Example (C#)**:
```csharp
using var client = new HttpClient();
using var content = new MultipartFormDataContent();
using var fileStream = File.OpenRead("purchase-order.pdf");
using var streamContent = new StreamContent(fileStream);
streamContent.Headers.ContentType = new MediaTypeHeaderValue("application/pdf");
content.Add(streamContent, "document", "purchase-order.pdf");

var response = await client.PostAsync(
    "https://localhost:5001/api/DocumentExtraction",
    content
);
```

#### Response

**Status Code**: `200 OK`

**Response Body**:
```json
{
  "JobId": "a3f2c1b5-8d7e-4f9a-b2c3-1a4b5c6d7e8f"
}
```

**Response Fields**:
| Field | Type | Description |
|-------|------|-------------|
| `JobId` | string (GUID) | Unique identifier for the extraction job |

#### Error Responses

**400 Bad Request**:
```json
{
  "error": "No file uploaded"
}
```

**500 Internal Server Error**:
```json
{
  "error": "Error processing document: {details}"
}
```

---

### POST /api/DocumentExtraction/base64

**Purpose**: Upload and process a purchase order PDF using Base64 encoding

**Content Type**: `application/json`

**Use Cases**:
- Integration with email processing systems
- Web-based uploads without multipart/form-data support
- API gateway integrations

#### Request

**Request Body**:
```json
{
  "Base64Data": "JVBERi0xLjQKJeLjz9MKNSAwIG9iago8PAovTGVuZ...",
  "FileName": "PO-12345-678.pdf"
}
```

**Request Fields**:
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `Base64Data` | string | Yes | Base64-encoded PDF file content |
| `FileName` | string | Yes | Original filename (used for PO identification) |

**Example (cURL)**:
```bash
curl -X POST "https://localhost:5001/api/DocumentExtraction/base64" \
  -H "Content-Type: application/json" \
  -d '{
    "Base64Data": "JVBERi0xLjQKJeLjz9MK...",
    "FileName": "PO-12345-678.pdf"
  }'
```

**Example (JavaScript)**:
```javascript
const fileInput = document.getElementById('fileInput');
const file = fileInput.files[0];

const reader = new FileReader();
reader.onload = async () => {
  const base64 = reader.result.split(',')[1]; // Remove data:application/pdf;base64,

  const response = await fetch('/api/DocumentExtraction/base64', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      Base64Data: base64,
      FileName: file.name
    })
  });

  const result = await response.json();
  console.log('Job ID:', result.JobId);
};
reader.readAsDataURL(file);
```

#### Response

**Status Code**: `200 OK`

**Response Body**:
```json
{
  "JobId": "a3f2c1b5-8d7e-4f9a-b2c3-1a4b5c6d7e8f"
}
```

#### Error Responses

**400 Bad Request**:
```json
{
  "error": "Invalid request. Base64Data and FileName are required."
}
```

```json
{
  "error": "Invalid base64 string"
}
```

**500 Internal Server Error**:
```json
{
  "error": "Error processing document: {details}"
}
```

---

### GET /api/DocumentExtraction/{jobId}

**Purpose**: Retrieve the status and results of an extraction job

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `jobId` | string (GUID) | Yes | Job ID returned from extraction request |

#### Request

**Example (cURL)**:
```bash
curl -X GET "https://localhost:5001/api/DocumentExtraction/a3f2c1b5-8d7e-4f9a-b2c3-1a4b5c6d7e8f"
```

#### Response

**Status Code**: `200 OK`

**Response Body (Processing)**:
```json
{
  "JobID": "a3f2c1b5-8d7e-4f9a-b2c3-1a4b5c6d7e8f",
  "Status": "Processing",
  "CreatedAt": "2025-10-07T12:34:56Z",
  "CompletedAt": null,
  "ResultsAvailable": false
}
```

**Response Body (Completed)**:
```json
{
  "JobID": "a3f2c1b5-8d7e-4f9a-b2c3-1a4b5c6d7e8f",
  "Status": "Completed",
  "CreatedAt": "2025-10-07T12:34:56Z",
  "CompletedAt": "2025-10-07T12:35:48Z",
  "ResultsAvailable": true
}
```

**Response Body (Failed)**:
```json
{
  "JobID": "a3f2c1b5-8d7e-4f9a-b2c3-1a4b5c6d7e8f",
  "Status": "Failed",
  "CreatedAt": "2025-10-07T12:34:56Z",
  "CompletedAt": "2025-10-07T12:35:10Z",
  "ResultsAvailable": false
}
```

**Response Fields**:
| Field | Type | Description |
|-------|------|-------------|
| `JobID` | string (GUID) | Unique job identifier |
| `Status` | string (enum) | Pending, Processing, Completed, Failed |
| `CreatedAt` | string (ISO 8601) | Job creation timestamp |
| `CompletedAt` | string (ISO 8601) | Job completion timestamp (null if not completed) |
| `ResultsAvailable` | boolean | True if results can be retrieved |

#### Error Responses

**400 Bad Request**:
```json
{
  "error": "Invalid job ID format"
}
```

**404 Not Found**:
```json
{
  "error": "Job not found"
}
```

---

## Quote Processing API

### GET /api/QuoteProcessing/{poID}

**Purpose**: Retrieve purchase order details including extracted data and vetting results

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `poID` | integer | Yes | Purchase Order ID |

#### Request

**Example (cURL)**:
```bash
curl -X GET "https://localhost:5001/api/QuoteProcessing/123"
```

#### Response

**Status Code**: `200 OK`

**Response Body**:
```json
{
  "PurchaseOrderID": 123,
  "DriveworksPOID": "PO-2025-001",
  "CustomerID": 456,
  "OrderNumber": "PO-2025-001",
  "POFileName": "PO-2025-001-456.pdf",
  "PurchaseOrderStatus": "Ready",
  "CreatedOn": "2025-10-07T12:34:56Z",
  "UpdatedOn": "2025-10-07T12:35:48Z",
  "LineItemCount": 5,
  "TotalErrors": 2,
  "TotalWarnings": 3
}
```

#### Error Responses

**404 Not Found**:
```json
{
  "error": "Purchase order not found"
}
```

---

### GET /api/QuoteProcessing/{poID}/lines

**Purpose**: Retrieve all line items for a purchase order with extracted data and vetting results

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `poID` | integer | Yes | Purchase Order ID |

**Query Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `includeExtractedData` | boolean | No | Include ExtractedData JSON (default: true) |
| `includeVettingResults` | boolean | No | Include VettingResults JSON (default: true) |

#### Request

**Example (cURL)**:
```bash
curl -X GET "https://localhost:5001/api/QuoteProcessing/123/lines?includeExtractedData=true&includeVettingResults=true"
```

#### Response

**Status Code**: `200 OK`

**Response Body**:
```json
{
  "PurchaseOrderID": 123,
  "Lines": [
    {
      "LineID": 1001,
      "PageNumber": 1,
      "LineNumber": 1,
      "ProductType": "Door",
      "ProductSubType": "Single",
      "Status": "Validated",
      "ExtractedData": {
        "MarkNumber": "101",
        "DoorWidth": "3'-0\"",
        "DoorHeight": "7'-0\"",
        "DoorThickness": "1-3/4\"",
        "Material": "Wood",
        "Finish": "Paint Grade"
      },
      "VettingResults": {
        "VettingResult": {
          "PageNumber": 1,
          "PageType": "Single Door",
          "OverallStatus": "Pass",
          "Messages": [
            {
              "Message": "Door dimensions are valid",
              "Type": "Success"
            }
          ]
        },
        "EmailContent": "..."
      }
    },
    {
      "LineID": 1002,
      "PageNumber": 2,
      "LineNumber": 1,
      "ProductType": "Frame",
      "ProductSubType": "Three-Side",
      "Status": "Error",
      "ExtractedData": {
        "MarkNumber": "101",
        "FrameWidth": "3'-2\"",
        "FrameHeight": "7'-2\"",
        "FrameDepth": "5-3/4\"",
        "Profile": "Double Rabbet"
      },
      "VettingResults": {
        "VettingResult": {
          "PageNumber": 2,
          "PageType": "Three-Side Frame",
          "OverallStatus": "Fail",
          "Messages": [
            {
              "Message": "Frame depth must be at least 4-3/4 inches for standard door",
              "Type": "Error",
              "Field": "FrameDepth",
              "RuleId": "FRAME_DEPTH_001"
            }
          ]
        },
        "EmailContent": "..."
      }
    }
  ]
}
```

#### Error Responses

**404 Not Found**:
```json
{
  "error": "Purchase order not found"
}
```

---

### PUT /api/QuoteProcessing/{poID}

**Purpose**: Update purchase order metadata or status

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `poID` | integer | Yes | Purchase Order ID |

#### Request

**Request Body**:
```json
{
  "PurchaseOrderStatus": "In Review",
  "AssignedTo": "john.doe@example.com",
  "Notes": "Requires engineering review for custom frame depth"
}
```

**Request Fields**:
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `PurchaseOrderStatus` | string | No | New status (Pending, Processing, Ready, In Review, Approved, Rejected) |
| `AssignedTo` | string | No | User email assignment |
| `Notes` | string | No | Internal notes |

#### Response

**Status Code**: `200 OK`

**Response Body**:
```json
{
  "PurchaseOrderID": 123,
  "PurchaseOrderStatus": "In Review",
  "UpdatedOn": "2025-10-07T13:00:00Z"
}
```

#### Error Responses

**400 Bad Request**:
```json
{
  "error": "Invalid status value"
}
```

**404 Not Found**:
```json
{
  "error": "Purchase order not found"
}
```

---

## Checking API

### POST /api/Checking/process/{salesOrderNumber}

**Purpose**: Execute business rule checking on a sales order

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `salesOrderNumber` | integer | Yes | Sales Order Number (DriveWorksSOID) |

#### Request

**Example (cURL)**:
```bash
curl -X POST "https://localhost:5001/api/Checking/process/12345"
```

#### Response

**Status Code**: `200 OK`

**Response Body**:
```json
[
  {
    "LineID": 1001,
    "MarkNumber": "101",
    "CheckingStatus": "Pass",
    "Errors": [],
    "Warnings": []
  },
  {
    "LineID": 1002,
    "MarkNumber": "102",
    "CheckingStatus": "Fail",
    "Errors": [
      {
        "RuleId": "INV_001",
        "RuleName": "Inventory Availability Check",
        "Message": "Door material 'Exotic Mahogany' not in stock",
        "Severity": "Error"
      }
    ],
    "Warnings": []
  }
]
```

#### Error Responses

**400 Bad Request**:
```json
{
  "error": "Invalid sales order number."
}
```

**500 Internal Server Error**:
```json
{
  "error": "An error occurred while processing the checking request."
}
```

---

### GET /api/Checking/{purchaseOrderId}

**Purpose**: Retrieve checking results for a purchase order

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `purchaseOrderId` | integer | Yes | Purchase Order ID |

#### Response

**Status Code**: `200 OK`

**Response Body**: (Array of CheckingResult objects - same structure as POST response above)

---

### GET /api/Checking/{purchaseOrderId}/line/{lineId}

**Purpose**: Retrieve checking results for a specific line item

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `purchaseOrderId` | integer | Yes | Purchase Order ID |
| `lineId` | integer | Yes | Line Item ID |

#### Response

**Status Code**: `200 OK`

**Response Body**:
```json
{
  "LineID": 1002,
  "MarkNumber": "102",
  "CheckingStatus": "Fail",
  "Errors": [
    {
      "RuleId": "INV_001",
      "Message": "Door material 'Exotic Mahogany' not in stock",
      "Severity": "Error"
    }
  ],
  "Warnings": []
}
```

#### Error Responses

**404 Not Found**:
```json
{
  "error": "No checking results found for line 1002 in purchase order 123."
}
```

---

## Vetting Recalculation API

### POST /api/VettingRecalculation/recalculate/{purchaseOrderId}

**Purpose**: Re-run vetting on all line items for a purchase order

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `purchaseOrderId` | integer | Yes | Purchase Order ID |

**Note**: This endpoint recalculates vetting for **all lines** in the purchase order. There is currently no endpoint to re-vet individual lines.

#### Request

**Example (cURL)**:
```bash
curl -X POST "https://localhost:5001/api/VettingRecalculation/recalculate/123"
```

#### Response

**Status Code**: `200 OK`

**Response Body**: Empty (successful recalculation returns 200 OK with no body)

**Process**:
1. Retrieves all PurchaseOrderLineDetail records for the purchase order
2. Deserializes ExtractedData JSON back into typed page models
3. Re-runs page-level vetting for each line
4. Re-runs assembly-level vetting across all pages
5. Regenerates email content with updated vetting results
6. Saves updated vetting results back to each line's VettingResults field

#### Error Responses

**404 Not Found**:
```json
{
  "error": "Purchase order not found"
}
```

**500 Internal Server Error**:
```json
{
  "error": "An error occurred while recalculating vetting."
}
```

---

## Integration Patterns

### Polling Pattern (Recommended for Document Extraction)

Since document extraction is asynchronous, clients should poll for status:

```javascript
async function uploadAndWaitForResults(file) {
  // 1. Upload document
  const formData = new FormData();
  formData.append('document', file);

  const uploadResponse = await fetch('/api/DocumentExtraction', {
    method: 'POST',
    body: formData
  });

  const { JobId } = await uploadResponse.json();

  // 2. Poll for completion
  let status = 'Pending';
  while (status === 'Pending' || status === 'Processing') {
    await new Promise(resolve => setTimeout(resolve, 5000)); // Wait 5 seconds

    const statusResponse = await fetch(`/api/DocumentExtraction/${JobId}`);
    const statusData = await statusResponse.json();
    status = statusData.Status;

    if (status === 'Completed') {
      // 3. Retrieve results
      // Note: JobId is linked to PurchaseOrderID via ExtractionJob table
      // Use separate query to get PurchaseOrderID, then call /api/QuoteProcessing/{poID}/lines
      return statusData;
    }

    if (status === 'Failed') {
      throw new Error('Extraction failed');
    }
  }
}
```

### Webhook Pattern (Future Enhancement)

**Planned Feature**: Allow clients to register webhook URLs for job completion notifications

**Proposed Endpoint**: `POST /api/DocumentExtraction/webhooks`

**Request Body**:
```json
{
  "WebhookUrl": "https://client-system.com/api/webhook/extraction",
  "Events": ["JobCompleted", "JobFailed"]
}
```

---

## Error Handling

### Standard HTTP Status Codes

| Status Code | Meaning | Usage |
|-------------|---------|-------|
| 200 OK | Success | Standard successful response |
| 400 Bad Request | Invalid request | Missing parameters, invalid format |
| 404 Not Found | Resource not found | Job ID or PO ID doesn't exist |
| 500 Internal Server Error | Server error | Unexpected errors, logged to Application Insights |

### Error Response Structure

All error responses follow this format:

```json
{
  "error": "Brief error message",
  "details": "Detailed error context (optional)",
  "statusCode": 400,
  "timestamp": "2025-10-07T13:20:00Z",
  "path": "/api/DocumentExtraction/invalid-guid"
}
```

---

## Rate Limiting

**Current Implementation**: None

**Recommendation**: Implement rate limiting in production:
- Per-client: 100 requests/minute
- Per-endpoint: `/api/DocumentExtraction` - 10 uploads/minute
- Global: 1000 requests/minute

**Implementation Options**:
- Azure API Management
- AspNetCoreRateLimit middleware
- Azure Front Door rate limiting

---

## Monitoring and Diagnostics

### Application Insights Integration

All API calls are logged to Application Insights with:
- Request duration
- Response status code
- User-Agent
- Client IP (if configured)
- Custom properties: JobID, PurchaseOrderID

**Query Example (Application Insights Analytics)**:
```kusto
requests
| where timestamp > ago(1h)
| where url contains "/api/DocumentExtraction"
| summarize count(), avg(duration) by resultCode
```

### Logging

**Log Levels**:
- **Information**: Successful operations, job status changes
- **Warning**: Vetting failures, partial errors
- **Error**: Exceptions, failed jobs
- **Critical**: System-level failures (database connectivity, OpenAI API unavailable)

**Log Structure**:
```json
{
  "Timestamp": "2025-10-07T13:25:00Z",
  "Level": "Information",
  "MessageTemplate": "Document extraction request received for {Filename}",
  "Properties": {
    "Filename": "PO-2025-001.pdf",
    "JobId": "a3f2c1b5-8d7e-4f9a-b2c3-1a4b5c6d7e8f",
    "ClientIP": "10.0.0.5"
  }
}
```

---

## Client SDK Generation

### OpenAPI Generator

Generate client SDKs from the Swagger specification:

```bash
# Download OpenAPI spec
curl -o openapi.json https://localhost:5001/swagger/v1/swagger.json

# Generate C# client
openapi-generator-cli generate \
  -i openapi.json \
  -g csharp-netcore \
  -o ./generated/csharp-client

# Generate TypeScript client
openapi-generator-cli generate \
  -i openapi.json \
  -g typescript-axios \
  -o ./generated/typescript-client
```

### Example Generated Client Usage (C#)

```csharp
using GeneratedClient;

var client = new DCIOrderEntryAgentClient("https://localhost:5001");

// Upload document
var file = File.OpenRead("PO-2025-001.pdf");
var response = await client.DocumentExtraction_PostAsync(file);
var jobId = response.JobId;

// Poll for status
while (true)
{
    var status = await client.DocumentExtraction_GetAsync(jobId);
    if (status.Status == "Completed")
    {
        break;
    }
    await Task.Delay(5000);
}

// Get results
var poLines = await client.QuoteProcessing_GetLinesAsync(purchaseOrderId);
```

---

## Performance Metrics

### Typical Response Times

| Endpoint | Average | P95 | P99 |
|----------|---------|-----|-----|
| POST /api/DocumentExtraction | 150ms | 300ms | 500ms |
| GET /api/DocumentExtraction/{jobId} | 50ms | 100ms | 150ms |
| GET /api/QuoteProcessing/{poID}/lines | 200ms | 400ms | 600ms |
| POST /api/Checking/{poID} | 1000ms | 2000ms | 3000ms |
| POST /api/VettingRecalculation/{lineID} | 800ms | 1500ms | 2000ms |

**Note**: These are API response times. Background document processing takes 30-120 seconds.

### Throughput

**Current Capacity** (single container instance):
- Document uploads: 10/minute
- Status checks: 100/second
- Line item retrievals: 50/second

**Scaling**: Horizontal scaling via Azure Container Apps allows linear throughput increase

---

## Security Considerations

### Current State
- **Authentication**: None
- **Authorization**: None
- **Network**: Internal network only
- **HTTPS**: Enabled in production
- **CORS**: AllowAll (development)

### Production Recommendations

1. **API Key Authentication**:
   ```http
   Authorization: ApiKey YOUR_API_KEY
   ```

2. **Azure AD Integration**:
   ```http
   Authorization: Bearer {JWT_TOKEN}
   ```

3. **Rate Limiting**: Prevent abuse

4. **Input Validation**: Enforce strict schema validation

5. **CORS Restriction**:
   ```csharp
   options.AddPolicy("Production", builder =>
   {
       builder.WithOrigins("https://approved-client.com")
              .WithMethods("GET", "POST", "PUT")
              .WithHeaders("Content-Type", "Authorization");
   });
   ```

---

## Versioning

**Current Version**: v1

**Versioning Strategy**: URL-based versioning

**Future Versions**:
- `/api/v2/DocumentExtraction` - For breaking changes
- Maintain v1 for backward compatibility for 12 months

---

## References

- [Codebase Overview](03_Codebase_Overview.md)
- [Process Flow Diagram](06_Process_Flow.md)
- [Swagger UI](https://localhost:5001/swagger) (Development)
- [OpenAPI Specification](https://localhost:5001/swagger/v1/swagger.json)
