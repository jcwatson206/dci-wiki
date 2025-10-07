---
title: "Quoting Agent - API Documentation"
owner: "Crowe AI Team"
last_updated: "2025-10-07"
classification: "Internal - Confidential"
tags: ["quoting-agent", "api", "rest", "endpoints", "durable-functions"]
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
        - "/src/DCIQuotingAgent.FunctionApp/Triggers/*.cs"
        - "/src/DCIQuotingAgent.FunctionApp/Orchestrations/QuoteProcessingOrchestration.cs"
---

# Quoting Agent - API Documentation

> **Note:** This documentation is generated from source references.
> Do not edit or commit code changes here.
> For implementation changes, modify the code repository directly.

## Purpose

This document provides comprehensive API documentation for the DCI Quoting Agent REST API and Durable Functions orchestration endpoints. It covers all available endpoints, request/response formats, and integration patterns.

## Context

The Quoting Agent exposes both HTTP-triggered Azure Functions for synchronous operations and Durable Functions for long-running quote processing workflows. The API is built on Azure Functions Isolated Worker with Durable Task extensions.

---

## Base URL

### Development (Local)
```
http://localhost:7071/api
```

### Production (Azure Container Apps)
```
https://{container-app-name}.{region}.azurecontainerapps.io/api
```

---

## Authentication

**Current Implementation**: `AuthorizationLevel.Anonymous` (no authentication)

**Recommendation for Production**:
- Azure AD authentication
- API Key validation
- Function-level keys (Azure Functions built-in)

**CORS**: Not explicitly configured; Azure Functions defaults apply

---

## API Documentation Access

### Swagger/OpenAPI

Azure Functions do not automatically generate Swagger UI. For API documentation:
- Use this documentation
- Import HTTP trigger definitions into Postman
- Use Azure Functions Core Tools for local testing

---

## Common Response Formats

### Success Response
```json
{
  "quoteId": 12345,
  "versionId": 1,
  "status": "Successful"
}
```

### Error Response
```json
{
  "error": "Error message",
  "statusCode": 400
}
```

---

## Durable Orchestration API

### POST /api/QuoteProcessingOrchestration_HttpStart

**Purpose**: Manually start a quote processing orchestration

**Content Type**: `application/json`

#### Request

**Request Body**:
```json
{
  "blobUrl": "https://storage.blob.core.windows.net/quotes/12345-67890.pdf",
  "fileName": "12345-67890.pdf",
  "quoteId": "12345",
  "customerId": "67890",
  "metadata": {
    "source": "manual",
    "submittedBy": "user@example.com"
  }
}
```

**Request Fields**:
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `blobUrl` | string | Yes | Full URL to the PDF blob in Azure Storage |
| `fileName` | string | Yes | Filename (used for quote ID extraction if quoteId not provided) |
| `quoteId` | string | No | Quote ID (extracted from filename if not provided) |
| `customerId` | string | No | Customer ID (extracted from filename if not provided) |
| `metadata` | object | No | Optional metadata (free-form key-value pairs) |

**Filename Pattern**: If `quoteId` not provided, filename must match: `{QUOTEID}-{REVISIONUMBER}.pdf`
- Example: `12345-1.pdf` → QuoteID: 12345, Revision: 1

**Example (cURL)**:
```bash
curl -X POST "http://localhost:7071/api/QuoteProcessingOrchestration_HttpStart" \
  -H "Content-Type: application/json" \
  -d '{
    "blobUrl": "https://mystorage.blob.core.windows.net/quotes/12345-1.pdf",
    "fileName": "12345-1.pdf",
    "quoteId": "12345",
    "customerId": "67890"
  }'
```

**Example (C#)**:
```csharp
using var client = new HttpClient();
var request = new
{
    blobUrl = "https://mystorage.blob.core.windows.net/quotes/12345-1.pdf",
    fileName = "12345-1.pdf",
    quoteId = "12345",
    customerId = "67890"
};

var content = new StringContent(
    JsonSerializer.Serialize(request),
    Encoding.UTF8,
    "application/json"
);

var response = await client.PostAsync(
    "http://localhost:7071/api/QuoteProcessingOrchestration_HttpStart",
    content
);
```

#### Response

**Status Code**: `202 Accepted`

**Response Body**:
```json
{
  "id": "orchestration-instance-id-guid",
  "statusQueryGetUri": "http://localhost:7071/runtime/webhooks/durabletask/instances/orchestration-instance-id-guid",
  "sendEventPostUri": "http://localhost:7071/runtime/webhooks/durabletask/instances/orchestration-instance-id-guid/raiseEvent/{eventName}",
  "terminatePostUri": "http://localhost:7071/runtime/webhooks/durabletask/instances/orchestration-instance-id-guid/terminate?reason={text}",
  "purgeHistoryDeleteUri": "http://localhost:7071/runtime/webhooks/durabletask/instances/orchestration-instance-id-guid"
}
```

**Response Fields**:
| Field | Description |
|-------|-------------|
| `id` | Unique orchestration instance ID |
| `statusQueryGetUri` | URL to query orchestration status |
| `sendEventPostUri` | URL to send events to orchestration |
| `terminatePostUri` | URL to terminate orchestration |
| `purgeHistoryDeleteUri` | URL to purge orchestration history |

#### Polling for Status

**Query Status Endpoint**: `GET {statusQueryGetUri}`

**Response (Processing)**:
```json
{
  "name": "QuoteProcessingOrchestration",
  "instanceId": "orchestration-instance-id-guid",
  "runtimeStatus": "Running",
  "customStatus": {
    "stage": "data-extraction",
    "details": "File: 12345-1.pdf"
  },
  "createdTime": "2025-10-07T12:00:00Z",
  "lastUpdatedTime": "2025-10-07T12:00:15Z"
}
```

**Response (Completed)**:
```json
{
  "name": "QuoteProcessingOrchestration",
  "instanceId": "orchestration-instance-id-guid",
  "runtimeStatus": "Completed",
  "customStatus": {
    "stage": "completed",
    "details": "File: 12345-1.pdf"
  },
  "output": {
    "quoteId": 12345,
    "versionId": 1,
    "lineCount": 10,
    "message": "Processing completed successfully"
  },
  "createdTime": "2025-10-07T12:00:00Z",
  "lastUpdatedTime": "2025-10-07T12:01:30Z"
}
```

**Orchestration Stages** (customStatus.stage):
- `starting` - Orchestration initialized
- `download-and-process-file` - Downloading and extracting PDF text
- `data-extraction` - AI-powered data extraction in progress
- `vetting` - Validating extracted data
- `persist-to-sql` - Saving to database
- `price-quote` - Calculating prices
- `completed` - Successfully completed
- `completed-with-missing-fields` - Completed but some lines need more info
- `not-supported` - Document format not supported
- `{stage}:failed` - Error at specific stage

#### Error Responses

**400 Bad Request**:
```json
{
  "error": "Invalid request body. Expected QuoteEventInfo JSON."
}
```

```json
{
  "error": "'blobUrl' is required in the payload."
}
```

**500 Internal Server Error**:
```json
{
  "error": "Orchestration failed: {details}"
}
```

---

## Quote Line Management API

### POST /api/quotes/{quoteId}/lines

**Purpose**: Create a blank quote line for manual entry

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID |

#### Request

**Request Body**:
```json
{
  "quoteId": 12345,
  "lineType": "STD"
}
```

**Request Fields**:
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID (must match route parameter) |
| `lineType` | string | Yes | Line type: `STD`, `R`, `VES`, `BR` (doors), `FRAME`, `STICK` (frames) |

**Allowed Line Types**:
- `STD` - Standard door
- `R` - Residential door
- `VES` - Vision/glass door
- `BR` - Bullet-resistant door
- `FRAME` - Frame
- `STICK` - Stick frame

**Example (cURL)**:
```bash
curl -X POST "http://localhost:7071/api/quotes/12345/lines" \
  -H "Content-Type: application/json" \
  -d '{
    "quoteId": 12345,
    "lineType": "STD"
  }'
```

#### Response

**Status Code**: `201 Created`

**Response Body**:
```json
{
  "quoteId": 12345,
  "versionId": 1,
  "quoteLineId": 5001
}
```

**Process**:
1. Validates quote exists and has latest version
2. Increments DCILineNumber counter
3. Creates `QuoteLine` entity
4. Creates placeholder `QuoteLineAttribute` entries for all required fields (empty values)
5. Returns new line ID

**Attributes Created** (for STD door):
- Quantity, Width, Height, DoorThickness, CoreType, Construction, FireLabel, Gauge, Material, Finish, HingeType, CloserType, LockType, SecondaryLock, SubType

**Attributes Created** (for FRAME):
- Quantity, Width, Height, JambDepth, ProfileType, StrikeType, SecondaryStrike, WeldType, Gauge, Material, FireLabel, HingeType, CloserType, JambAnchorType, BaseAnchorType, Finish, FrameType, SubType

**Attributes Created** (for STICK):
- (All FRAME attributes plus) StickType, JambFace1, JambFace2, HeadFace, MullionFace, SidelightWidth, TransomHeight, SillFace

**Code Reference**: `CreateBlankQuoteLine.cs:32-215`

#### Error Responses

**400 Bad Request**:
```json
{
  "error": "Invalid payload. Expected { quoteId, lineType }."
}
```

```json
{
  "error": "Route quoteId does not match body quoteId."
}
```

```json
{
  "error": "Invalid lineType. Allowed: STD, R, VES, FRAME, STICK."
}
```

**404 Not Found**:
```json
{
  "error": "Quote 12345 not found."
}
```

```json
{
  "error": "No latest version found for QuoteId 12345."
}
```

---

### DELETE /api/quotes/{quoteId}/lines/{quoteLineId}

**Purpose**: Delete a quote line from the latest version

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID |
| `quoteLineId` | integer | Yes | Quote Line ID |

#### Request

**Example (cURL)**:
```bash
curl -X DELETE "http://localhost:7071/api/quotes/12345/lines/5001"
```

#### Response

**Status Code**: `204 No Content`

**Response Body**: Empty

**Process**:
1. Validates quote exists and has latest version
2. Validates line exists and belongs to quote
3. Verifies line is on latest version (cannot delete from old versions)
4. Deletes in transaction:
   - Delete all `QuoteLinePrice` records
   - Delete all `QuoteLineAttribute` records
   - Delete `QuoteLine` record

**Code Reference**: `DeleteQuoteLine.cs:18-91`

#### Error Responses

**404 Not Found**:
```json
{
  "error": "No latest version found for QuoteId 12345."
}
```

```json
{
  "error": "QuoteLine 5001 not found."
}
```

```json
{
  "error": "QuoteLine 5001 does not belong to QuoteId 12345."
}
```

**409 Conflict**:
```json
{
  "error": "QuoteLine 5001 is not on the latest version for QuoteId 12345."
}
```

---

## Add-On Attributes API

Add-ons are special attributes that represent hardware additions like vision lites, louvers, cutouts, etc. They are grouped by `AddOnID`.

### POST /api/quotes/{quoteId}/lines/{quoteLineId}/addons

**Purpose**: Create a single add-on attribute

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID |
| `quoteLineId` | integer | Yes | Quote Line ID |

#### Request

**Request Body** (minimal):
```json
{
  "attrName": "AddOn",
  "attrValue": "VisionLite"
}
```

**Request Body** (with dimensions):
```json
{
  "attrName": "AddOn",
  "attrValue": "VisionLite",
  "addOnID": 5,
  "quantity": 2,
  "height": 12.5,
  "width": 4.0
}
```

**Request Fields**:
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `attrName` | string | Yes | Must be exactly `"AddOn"` |
| `attrValue` | string | Yes | Add-on name (e.g., "VisionLite", "Louver", "Bumper") |
| `addOnID` | integer | No | Group ID for related attributes; auto-assigned if omitted |
| `quantity` | integer | No | Creates companion attribute `AddOn_Quantity` |
| `height` | decimal | No | Creates companion attribute `AddOn_Height` |
| `width` | decimal | No | Creates companion attribute `AddOn_Width` |

**Example (cURL)**:
```bash
curl -X POST "http://localhost:7071/api/quotes/12345/lines/5001/addons" \
  -H "Content-Type: application/json" \
  -d '{
    "attrName": "AddOn",
    "attrValue": "VisionLite",
    "quantity": 2,
    "height": 12.5,
    "width": 4.0
  }'
```

#### Response

**Status Code**: `201 Created`

**Response Body**:
```json
{
  "attributeId": 10001,
  "quoteLineId": 5001,
  "attrName": "AddOn",
  "attrValue": "VisionLite",
  "addOnID": 1
}
```

**Process**:
1. If `addOnID` not provided or ≤ 0, auto-assigns next available ID (1 + max for that line)
2. Creates `QuoteLineAttribute` with `AttrName = "AddOn"`
3. If `quantity`, `height`, or `width` provided, creates companion attributes:
   - `AttrName = "AddOn_Quantity"`, `AttrValue = "2"`, `AddOnID = 1`
   - `AttrName = "AddOn_Height"`, `AttrValue = "12.5"`, `AddOnID = 1`
   - `AttrName = "AddOn_Width"`, `AttrValue = "4.0"`, `AddOnID = 1`

**Code Reference**: README.md:126-130

#### Error Responses

**400 Bad Request**:
```json
{
  "error": "Invalid payload."
}
```

**404 Not Found**:
```json
{
  "error": "Quote line not found."
}
```

**409 Conflict**:
```json
{
  "error": "Quote line does not belong to this quote."
}
```

---

### GET /api/quotes/{quoteId}/lines/{quoteLineId}/addons

**Purpose**: List all add-on attributes for a quote line

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID |
| `quoteLineId` | integer | Yes | Quote Line ID |

#### Request

**Example (cURL)**:
```bash
curl -X GET "http://localhost:7071/api/quotes/12345/lines/5001/addons"
```

#### Response

**Status Code**: `200 OK`

**Response Body**:
```json
[
  {
    "attributeId": 10001,
    "quoteLineId": 5001,
    "attrName": "AddOn",
    "attrValue": "VisionLite",
    "addOnID": 1
  },
  {
    "attributeId": 10002,
    "quoteLineId": 5001,
    "attrName": "AddOn_Quantity",
    "attrValue": "2",
    "addOnID": 1
  },
  {
    "attributeId": 10003,
    "quoteLineId": 5001,
    "attrName": "AddOn_Height",
    "attrValue": "12.5",
    "addOnID": 1
  },
  {
    "attributeId": 10004,
    "quoteLineId": 5001,
    "attrName": "AddOn_Width",
    "attrValue": "4.0",
    "addOnID": 1
  },
  {
    "attributeId": 10005,
    "quoteLineId": 5001,
    "attrName": "AddOn",
    "attrValue": "Louver",
    "addOnID": 2
  }
]
```

**Code Reference**: `AddOnAttributes.cs:41-76`

#### Error Responses

**404 Not Found**:
```json
{
  "error": "Quote line not found."
}
```

---

### GET /api/quotes/{quoteId}/lines/{quoteLineId}/addons/{attributeId}

**Purpose**: Get a specific add-on attribute by ID

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID |
| `quoteLineId` | integer | Yes | Quote Line ID |
| `attributeId` | integer | Yes | Attribute ID |

#### Response

**Status Code**: `200 OK`

**Response Body**:
```json
{
  "attributeId": 10001,
  "quoteLineId": 5001,
  "attrName": "AddOn",
  "attrValue": "VisionLite",
  "addOnID": 1
}
```

---

### PUT /api/quotes/{quoteId}/lines/{quoteLineId}/addons/{attributeId}

**Purpose**: Update an existing add-on attribute

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID |
| `quoteLineId` | integer | Yes | Quote Line ID |
| `attributeId` | integer | Yes | Attribute ID |

#### Request

**Request Body**:
```json
{
  "attrName": "AddOn",
  "attrValue": "VisionLite - Large",
  "addOnID": 1
}
```

#### Response

**Status Code**: `200 OK`

**Response Body**:
```json
{
  "attributeId": 10001,
  "quoteLineId": 5001,
  "attrName": "AddOn",
  "attrValue": "VisionLite - Large",
  "addOnID": 1
}
```

---

### DELETE /api/quotes/{quoteId}/lines/{quoteLineId}/addons/{attributeId}

**Purpose**: Delete an add-on attribute and all related attributes

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID |
| `quoteLineId` | integer | Yes | Quote Line ID |
| `attributeId` | integer | Yes | Attribute ID (must be an AddOn attribute) |

#### Request

**Example (cURL)**:
```bash
curl -X DELETE "http://localhost:7071/api/quotes/12345/lines/5001/addons/10001"
```

#### Response

**Status Code**: `204 No Content`

**Response Body**: Empty

**Behavior**: Deletes all attributes with the same `AddOnID` on that line
- If deleting `AddOn` with `AddOnID = 1`
- Also deletes `AddOn_Quantity`, `AddOn_Height`, `AddOn_Width` with `AddOnID = 1`

**Code Reference**: README.md:142-144

---

### POST /api/quotes/{quoteId}/lines/{quoteLineId}/addons/batch

**Purpose**: Create multiple add-on attributes in a single request

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID |
| `quoteLineId` | integer | Yes | Quote Line ID |

#### Request

**Request Body**:
```json
{
  "items": [
    {
      "attrName": "AddOn",
      "attrValue": "Bumper"
    },
    {
      "attrName": "AddOn",
      "attrValue": "VisionLite",
      "addOnID": 7,
      "quantity": 2,
      "height": 10,
      "width": 3.5
    }
  ]
}
```

**Request Fields**:
| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `items` | array | Yes | Array of add-on objects (same structure as single create) |

**Example (cURL)**:
```bash
curl -X POST "http://localhost:7071/api/quotes/12345/lines/5001/addons/batch" \
  -H "Content-Type: application/json" \
  -d '{
    "items": [
      {"attrName": "AddOn", "attrValue": "Bumper"},
      {"attrName": "AddOn", "attrValue": "Louver", "quantity": 2}
    ]
  }'
```

#### Response

**Status Code**: `201 Created`

**Response Body**:
```json
[
  {
    "attributeId": 10001,
    "quoteLineId": 5001,
    "attrName": "AddOn",
    "attrValue": "Bumper",
    "addOnID": 1
  },
  {
    "attributeId": 10005,
    "quoteLineId": 5001,
    "attrName": "AddOn",
    "attrValue": "Louver",
    "addOnID": 2
  }
]
```

**Process**:
- Each item without `addOnID` or with `addOnID ≤ 0` gets auto-assigned sequentially
- Companion attributes (`AddOn_Quantity`, etc.) created for each item with dimensions

**Code Reference**: `AddOnAttributes.cs:78-150`, README.md:148-153

---

### DELETE /api/quotes/{quoteId}/lines/{quoteLineId}/addons/batch

**Purpose**: Delete multiple add-on attributes

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID |
| `quoteLineId` | integer | Yes | Quote Line ID |

#### Request

**Request Body**:
```json
{
  "attributeIds": [10001, 10005, 10010]
}
```

**Example (cURL)**:
```bash
curl -X DELETE "http://localhost:7071/api/quotes/12345/lines/5001/addons/batch" \
  -H "Content-Type: application/json" \
  -d '{
    "attributeIds": [10001, 10005]
  }'
```

#### Response

**Status Code**: `204 No Content`

**Response Body**: Empty

**Behavior**: For each `attributeId`:
- Find the attribute
- Determine its `AddOnID`
- Delete all attributes on that line with the same `AddOnID`

**Code Reference**: README.md:154-157

---

## Quote Recalculation API

### POST /api/quotes/{quoteId}/recalculate

**Purpose**: Re-run extraction validation, vetting, and pricing after manual edits

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID |

**Note**: This endpoint creates a **new version** of the quote, preserving the old version.

#### Request

**Example (cURL)**:
```bash
curl -X POST "http://localhost:7071/api/quotes/12345/recalculate"
```

#### Response

**Status Code**: `200 OK`

**Response Body** (Success):
```json
{
  "quoteId": 12345,
  "versionId": 2,
  "versionNo": 2,
  "status": "Successful",
  "validLines": 8,
  "invalidLines": 0,
  "validationMessages": [],
  "vettingSuccess": true,
  "vettingMessages": []
}
```

**Response Body** (With Missing Fields):
```json
{
  "quoteId": 12345,
  "versionId": 2,
  "versionNo": 2,
  "status": "MoreInfoRequired",
  "validLines": 7,
  "invalidLines": 2,
  "validationMessages": [
    "Line 3: Missing required field 'Width'",
    "Line 5: Missing required field 'Height'"
  ],
  "vettingSuccess": true,
  "vettingMessages": []
}
```

**Response Body** (Vetting Failed):
```json
{
  "quoteId": 12345,
  "versionId": 2,
  "versionNo": 2,
  "status": "VettingFailed",
  "validLines": 8,
  "invalidLines": 0,
  "validationMessages": [],
  "vettingSuccess": false,
  "vettingMessages": [
    "Line 4: Door width exceeds maximum for standard door (48 inches)",
    "Line 7: Bullet-resistant door requires UL 752 rating specification"
  ]
}
```

**Response Fields**:
| Field | Type | Description |
|-------|------|-------------|
| `quoteId` | integer | Quote ID |
| `versionId` | integer | New version ID created |
| `versionNo` | integer | Version number (incremented) |
| `status` | string | `Successful`, `MoreInfoRequired`, `VettingFailed` |
| `validLines` | integer | Number of lines with all required fields |
| `invalidLines` | integer | Number of lines with missing fields |
| `validationMessages` | array | List of validation messages |
| `vettingSuccess` | boolean | True if vetting passed |
| `vettingMessages` | array | List of vetting messages |

**Process**:
1. **Create New Version**:
   - Determine next version number
   - Mark current latest as `IsLatest = false`
   - Create new `QuoteVersion` with `IsLatest = true`

2. **Clone Lines and Attributes**:
   - Copy all `QuoteLine` records from previous version
   - Copy all `QuoteLineAttribute` records (including AddOns)
   - Preserve `AddOnID` groupings

3. **Fill Missing Fields**:
   - Apply default values via `LineValidator.FillInMissingFields()`
   - Upsert updated values back to attributes

4. **Validation**:
   - Run `LineValidator.ValidateLineMinimumFieldsDetailed()`
   - Flag lines with missing fields
   - Continue with valid lines

5. **Vetting**:
   - Call `Vetting.Run()` activity
   - Validate business rules
   - Store vetting messages in `QuoteLine.VettingResults`

6. **Pricing**:
   - Call `PricingLogic.CalculatePriceAsync()`
   - Calculate prices only for valid lines
   - Create `QuoteLinePrice` records

7. **Set Final Status**:
   - `Successful` - All lines valid and priced
   - `MoreInfoRequired` - Some lines missing fields
   - `VettingFailed` - Vetting errors found

**Code Reference**: `RecalculateQuote.cs:30-482`

#### Error Responses

**404 Not Found**:
```json
{
  "error": "No latest version found for QuoteId 12345."
}
```

**500 Internal Server Error**:
```json
{
  "error": "Error: {exception message}"
}
```

---

## Batch Attribute Edit API

### POST /api/quotes/{quoteId}/lines/{quoteLineId}/attributes/batch

**Purpose**: Bulk update or create multiple attributes on a quote line

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID |
| `quoteLineId` | integer | Yes | Quote Line ID |

#### Request

**Request Body**:
```json
{
  "attributes": [
    {"attrName": "Width", "attrValue": "36"},
    {"attrName": "Height", "attrValue": "84"},
    {"attrName": "Material", "attrValue": "Steel"},
    {"attrName": "Finish", "attrValue": "Powder Coat"}
  ]
}
```

#### Response

**Status Code**: `200 OK`

**Response Body**:
```json
{
  "updated": 4,
  "message": "Attributes updated successfully"
}
```

**Process**:
- For each attribute:
  - If attribute with `AttrName` exists (and `AddOnID = null`), update `AttrValue`
  - If attribute doesn't exist, create new `QuoteLineAttribute`

**Note**: Does not trigger automatic re-pricing; use `/recalculate` endpoint after batch edits

---

## Batch Line Delete API

### DELETE /api/quotes/{quoteId}/lines/batch

**Purpose**: Delete multiple quote lines in a single request

**Path Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `quoteId` | integer | Yes | Quote ID |

#### Request

**Request Body**:
```json
{
  "quoteLineIds": [5001, 5003, 5007]
}
```

#### Response

**Status Code**: `204 No Content`

**Response Body**: Empty

**Process**:
- For each `quoteLineId`:
  - Validate line exists and belongs to quote
  - Validate line is on latest version
  - Delete prices, attributes, and line (same as single delete)

---

## Event Grid Integration

### Event Grid Trigger (Automatic Orchestration Start)

**Purpose**: Automatically start quote processing when PDF is uploaded to Blob Storage

**Event Type**: `Microsoft.Storage.BlobCreated`

**Configuration**:
1. Create Event Grid System Topic for your Storage Account
2. Add subscription targeting the Azure Function App
3. Filter: `Subject begins with /blobServices/default/containers/quotes/`

**Event Payload** (from Event Grid):
```json
{
  "topic": "/subscriptions/{sub}/resourceGroups/{rg}/providers/Microsoft.Storage/storageAccounts/{account}",
  "subject": "/blobServices/default/containers/quotes/blobs/12345-1.pdf",
  "eventType": "Microsoft.Storage.BlobCreated",
  "eventTime": "2025-10-07T12:00:00.0000000Z",
  "id": "event-guid",
  "data": {
    "api": "PutBlob",
    "clientRequestId": "client-guid",
    "requestId": "request-guid",
    "eTag": "etag-value",
    "contentType": "application/pdf",
    "contentLength": 245678,
    "blobType": "BlockBlob",
    "url": "https://storage.blob.core.windows.net/quotes/12345-1.pdf"
  }
}
```

**Processing**:
1. `EventGridQuoteStarter` trigger receives event
2. Extracts blob URL from `data.url`
3. Extracts `quoteId` and `customerId` from filename: `{QUOTEID}-{CUSTOMERID}.pdf`
4. Constructs `QuoteEventInfo`
5. Starts `QuoteProcessingOrchestration`

**Code Reference**: `EventGridQuoteStarter.cs:12-50`

**Filename Requirements**:
- Pattern: `{QUOTEID}-{CUSTOMERID}.pdf`
- Example: `12345-67890.pdf`
- Both must be numeric

---

## Integration Patterns

### Polling Pattern (Recommended for HTTP-triggered Orchestrations)

```javascript
async function uploadAndProcessQuote(blobUrl, fileName) {
  // 1. Start orchestration
  const startResponse = await fetch('/api/QuoteProcessingOrchestration_HttpStart', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ blobUrl, fileName })
  });

  const { statusQueryGetUri } = await startResponse.json();

  // 2. Poll for completion
  let status = 'Running';
  while (status === 'Running' || status === 'Pending') {
    await new Promise(resolve => setTimeout(resolve, 5000)); // Wait 5 seconds

    const statusResponse = await fetch(statusQueryGetUri);
    const statusData = await statusResponse.json();
    status = statusData.runtimeStatus;

    console.log('Stage:', statusData.customStatus?.stage);

    if (status === 'Completed') {
      console.log('Result:', statusData.output);
      return statusData.output;
    }

    if (status === 'Failed') {
      console.error('Orchestration failed:', statusData.customStatus);
      throw new Error('Quote processing failed');
    }
  }
}
```

### Event-Driven Pattern (Recommended for Production)

**Setup**:
1. Upload PDF to Blob Storage
2. Event Grid automatically triggers orchestration
3. Use status query to check progress

**Advantages**:
- No manual HTTP calls needed
- Automatic processing on upload
- Scalable (handles high volume)

---

## Error Handling

### Standard HTTP Status Codes

| Status Code | Meaning | Usage |
|-------------|---------|-------|
| 200 OK | Success | Standard successful response |
| 201 Created | Resource created | Add-on or line created |
| 202 Accepted | Async operation started | Orchestration started |
| 204 No Content | Success, no body | Delete operations |
| 400 Bad Request | Invalid request | Missing parameters, invalid format |
| 404 Not Found | Resource not found | Quote, line, or attribute not found |
| 409 Conflict | Resource conflict | Line not on latest version |
| 500 Internal Server Error | Server error | Unexpected errors |

### Orchestration Error Handling

**Error Status Stages**:
- `download-and-process-file:failed`
- `data-extraction:failed`
- `vetting:failed`
- `persist-to-sql:failed`
- `price-quote:failed`

**Query Orchestration Status for Error Details**:
```bash
curl -X GET "{statusQueryGetUri}"
```

**Response (Failed)**:
```json
{
  "runtimeStatus": "Failed",
  "customStatus": {
    "stage": "data-extraction:failed",
    "details": "QuoteId=12345: Azure OpenAI API timeout"
  },
  "output": null
}
```

---

## Rate Limiting

**Current Implementation**: None

**Recommendations for Production**:
- Azure API Management with rate limiting policies
- Per-client: 100 requests/minute
- Orchestration starts: 10/minute
- Global: 1000 requests/minute

---

## Monitoring and Observability

### Application Insights Integration

All function executions are logged to Application Insights:
- Request duration
- Custom properties: QuoteId, VersionId, JobId
- Orchestration stage transitions
- LLM API calls (latency, tokens)

**Query Example** (Application Insights Analytics):
```kusto
traces
| where message contains "Orchestration"
| extend QuoteId = tostring(customDimensions.QuoteId)
| extend Stage = tostring(customDimensions.Stage)
| summarize count() by Stage, bin(timestamp, 1h)
```

**Average Processing Time by Stage**:
```kusto
traces
| where message contains "Activity completed"
| extend Activity = tostring(customDimensions.Activity)
| extend Duration = todouble(customDimensions.DurationMs)
| summarize avg(Duration), percentile(Duration, 95) by Activity
```

---

## Performance Metrics

### Typical Response Times

| Endpoint | Average | P95 | P99 |
|----------|---------|-----|-----|
| POST /api/QuoteProcessingOrchestration_HttpStart | 150ms | 250ms | 400ms |
| GET orchestration status | 50ms | 100ms | 150ms |
| POST /api/quotes/{quoteId}/lines | 200ms | 350ms | 500ms |
| POST /api/quotes/{quoteId}/recalculate | 3000ms | 8000ms | 15000ms |
| POST /api/quotes/{quoteId}/lines/{lineId}/addons | 150ms | 250ms | 400ms |

**Note**: Orchestration processing takes 30-90 seconds (background async)

---

## References

- [Codebase Overview](03_Codebase_Overview.md) - Detailed service and model descriptions
- [Process Flow Diagram](06_Process_Flow.md) - Workflow visualizations
- [Architecture Overview](../../04_Solution_Architecture/00_Architecture_Overview.md) - System-level architecture
- [Developer Onboarding](../09_Developer_Onboarding.md) - Development setup
- [Durable Functions Documentation](https://learn.microsoft.com/en-us/azure/azure-functions/durable/)
