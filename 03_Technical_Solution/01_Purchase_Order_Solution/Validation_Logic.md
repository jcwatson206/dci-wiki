---
title: "Purchase Order Solution - Validation Logic"
owner: "Crowe AI Delivery Team"
last_updated: "2025-10-06"
classification: "Internal - Confidential"
tags: ["purchase-order", "validation", "vetting", "business-rules"]
status: "Draft"
reviewer: "TBD"
completion: 80
code_reference:
  repo: "purchase-order-solution"
  branch: "main"
  files: ["/DCIOrderEntryAgent/Services/Vetting/", "/DCIOrderEntryAgent/Services/Checking/"]
---

# Purchase Order Solution - Validation Logic

## Purpose

This document describes the validation and vetting logic applied to extracted purchase order data. The validation system ensures data quality, business rule compliance, and compatibility with downstream DriveWorks systems before order processing.

## Context

The Purchase Order Solution implements a multi-layered validation approach called "vetting," which combines AI-extracted data quality checks with business rule validation. The vetting system categorizes issues by severity and provides actionable feedback for manual review when necessary.

## Implementation

### Vetting Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Vetting Orchestration                         │
│                      (IVettingService)                           │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                    Page-Level Vetting                            │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │            Door Type Vetting Strategies                   │  │
│  │  - ISingleDoorVettingStrategy                             │  │
│  │  - IPairDoorVettingStrategy                               │  │
│  │  - IDutchDoorVettingStrategy                              │  │
│  │  - IBifoldDoorVettingStrategy                             │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │            Frame Type Vetting Strategies                  │  │
│  │  - IThreeSideFrameVettingStrategy                         │  │
│  │  - IFlushFrameVettingStrategy                             │  │
│  │  - IKnockDownFrameVettingStrategy                         │  │
│  │  - ISplitFrameVettingStrategy                             │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                 Assembly-Level Vetting                           │
│                (IAssemblyVettingService)                         │
│  - Cross-page consistency validation                            │
│  - Door-to-frame compatibility checks                           │
│  - Hardware consistency validation                              │
│  - Opening number sequence verification                         │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│              DriveWorks Checking Services                        │
│                  (ICheckingService)                              │
│  - Validate against DriveWorks reference data                   │
│  - Hardware code verification                                   │
│  - Product configuration validation                             │
└─────────────────────────────────────────────────────────────────┘
```

### Vetting Message Categories

All vetting results are categorized by severity:

| Category | Purpose | Impact |
|----------|---------|--------|
| **Error** | Critical issues requiring correction | Blocks automatic processing |
| **Warning** | Potential issues requiring review | Flagged for manual review |
| **Info** | Informational messages | No blocking impact |
| **Success** | Validation passed | Confirms data quality |

### Page-Level Vetting

#### Door Vetting Strategies

**Single Door Vetting (`ISingleDoorVettingStrategy`):**

Validation Rules:
- **Required Fields**: Opening number, door width, door height, door type
- **Dimension Validation**: Width and height within acceptable ranges (e.g., 24"-48" width, 78"-96" height)
- **Material Validation**: Material code matches DriveWorks catalog
- **Finish Validation**: Finish code exists in DriveWorks database
- **Hardware Validation**: Hardware items are valid for single door type
- **Hardware Quantity**: Correct quantities based on door configuration
- **Swing Direction**: Valid swing direction specified (LH, RH, LHR, RHR)

**Pair Door Vetting (`IPairDoorVettingStrategy`):**

Additional validation beyond single door:
- **Dual Panel Validation**: Both active and inactive panel dimensions specified
- **Panel Symmetry**: Panels are compatible sizes
- **Hardware Pairing**: Hardware specified for both panels
- **Astragal Requirement**: Astragal specified for pair doors
- **Coordinator Requirement**: Door coordinator specified when required

**Dutch Door Vetting (`IDutchDoorVettingStrategy`):**

Specialized validation:
- **Section Heights**: Upper and lower section heights specified
- **Section Sum Validation**: Combined height matches total door height
- **Shelf Requirement**: Dutch door shelf specified
- **Hardware per Section**: Separate hardware for upper and lower sections

#### Frame Vetting Strategies

**Three-Side Frame Vetting (`IThreeSideFrameVettingStrategy`):**

Validation Rules:
- **Required Fields**: Opening number, frame width, frame height, frame depth
- **Dimension Compatibility**: Frame dimensions compatible with associated door
- **Clearance Validation**: Adequate clearance between door and frame
- **Material Validation**: Frame material compatible with door material
- **Anchor Type**: Appropriate anchors specified for wall type
- **Hinge Prep**: Hinge preparation matches door hardware

**Flush Frame Vetting (`IFlushFrameVettingStrategy`):**

Additional validation:
- **Wall Thickness**: Specified wall thickness within acceptable range
- **Flush Detail**: Flush detail type specified and valid
- **Casing Requirement**: Casing specified when required

**Knock-Down Frame Vetting (`IKnockDownFrameVettingStrategy`):**

Specialized validation:
- **Assembly Instructions**: KD frame assembly method specified
- **Fastener Specification**: Appropriate fasteners for KD assembly
- **Shipping Considerations**: Components packaged appropriately

### Assembly-Level Vetting

**Cross-Page Validation (`IAssemblyVettingService`):**

Validation Rules:
- **Opening Number Consistency**: Same opening number references on door and frame pages match
- **Dimension Compatibility**: Door dimensions fit within frame dimensions with proper clearance
- **Hardware Consistency**: Hardware specified on door page compatible with frame prep
- **Material Compatibility**: Door and frame materials are compatible
- **Finish Matching**: Door and frame finishes are coordinated
- **Sequence Validation**: Opening numbers follow logical sequence without duplicates

**Example Assembly Vetting Flow:**
```
Opening 101 - Single Door Page
Opening 101 - Three-Side Frame Page
→ Validate door fits frame
→ Validate hinge prep matches hardware
→ Validate materials are compatible
```

### DriveWorks Checking Services

**Order Checking (`ICheckingService`):**

Validation Against DriveWorks Database:
- **Hardware Code Validation**: All hardware codes exist in DriveWorks catalog
- **Product Configuration**: Door/frame configurations are buildable in DriveWorks
- **Pricing Validation**: Extracted pricing matches DriveWorks quote (if available)
- **Lead Time Validation**: Requested delivery date achievable
- **Customer Validation**: Customer ID exists and is active

**Assembly Checking (`ICheckingAssemblyService`):**

Advanced validation:
- **Bill of Materials Completeness**: All required components specified
- **Configuration Rules**: DriveWorks configuration rules satisfied
- **Incompatibility Detection**: Identifies incompatible component combinations

### Validation Rules Reference

#### Dimension Validation

**Door Dimensions:**
```
Width: 18" - 60" (standard range)
Height: 72" - 120" (standard range)
Thickness: 1-3/4" or 1-3/8" (standard)
```

**Frame Dimensions:**
```
Frame Width: Door Width + 4" - 6" (clearance)
Frame Height: Door Height + 1" - 3" (clearance)
Frame Depth: 4-3/4" - 10" (typical wall depths)
```

#### Hardware Quantity Rules

**Single Door Standard Hardware:**
- Hinges: 3 (doors ≤ 84"), 4 (doors > 84")
- Lockset: 1
- Closer: 1 (if specified)
- Stops: 1-2 (floor or wall mount)

**Pair Door Standard Hardware:**
- Hinges: 3-4 per leaf
- Locksets: 1-2 (active and/or inactive)
- Astragal: 1
- Coordinator: 1 (if specified)
- Closers: 1-2 (single or double egress)

#### Material Compatibility Matrix

| Door Material | Compatible Frame Materials |
|---------------|----------------------------|
| Wood | Wood, Steel, Aluminum |
| Steel | Steel, Aluminum |
| Aluminum | Aluminum, Steel |
| Fiberglass | Wood, Steel, Aluminum |

### Error Handling and Reporting

#### Vetting Result Structure

```csharp
VettingResult
{
    Severity: Error | Warning | Info | Success
    Message: string
    FieldName: string (optional)
    PageNumber: int
    OpeningNumber: string
    Category: string
}
```

#### Vetting Summary Email

After vetting completes, an email summary is generated including:
- **Total Pages Processed**: Count of pages
- **Errors**: Count and list of critical issues
- **Warnings**: Count and list of potential issues
- **Success Rate**: Percentage of clean extractions
- **Action Required**: List of pages needing manual review

### Testing

#### Validation Test Scenarios
- Valid door and frame combinations
- Invalid dimension ranges
- Missing required fields
- Incompatible material combinations
- Hardware quantity mismatches
- Cross-page inconsistencies
- DriveWorks reference data mismatches

#### Test Data
- Positive test cases (valid orders)
- Negative test cases (intentional errors)
- Edge cases (boundary dimensions, unusual configurations)

## Dependencies

### External Dependencies
- **DriveWorks Database** - Hardware catalog, material specifications, configuration rules
- **Business Rule Configuration** - Dimension ranges, quantity rules, compatibility matrices

### Internal Dependencies
- **Extraction Services** - Provides data for vetting
- **Interpretation Services** - Resolves hardware codes before vetting

## Maintenance Notes

### Extending Validation Rules

To add new vetting rules:
1. Identify the vetting strategy (door type, frame type, or assembly)
2. Implement validation logic in the appropriate strategy class
3. Add test cases for new rules
4. Update validation documentation

### Performance Characteristics
- **Page-level vetting**: < 100ms per page
- **Assembly-level vetting**: < 500ms per assembly
- **DriveWorks checking**: 1-3 seconds per order (database queries)

### Known Limitations
- Validation rules are embedded in code, require deployment for changes
- Some business rules require manual encoding, not dynamically configurable
- DriveWorks database connectivity required for checking services

### Future Enhancements
- Rule engine for configurable validation rules
- Machine learning-based anomaly detection
- Real-time validation feedback during extraction
- Automated rule updates based on DriveWorks catalog changes

## References

### Related Wiki Pages
- [Overview](./Overview.md) - Solution overview
- [Architecture](./Architecture.md) - System architecture
- [Data Processing](./Data_Processing.md) - Extraction pipeline
- [Deployment](./Deployment.md) - Deployment procedures

### Source Code References
- Vetting Services: `purchase-order-solution/DCIOrderEntryAgent/Services/Vetting/`
- Door Vetting: `purchase-order-solution/DCIOrderEntryAgent/Services/Vetting/Implementations/DoorTypeVetting/`
- Frame Vetting: `purchase-order-solution/DCIOrderEntryAgent/Services/Vetting/Implementations/FrameTypeVetting/`
- Checking Services: `purchase-order-solution/DCIOrderEntryAgent/Services/Checking/`

---

> **Note:** This documentation is generated from source references in the purchase-order-solution repository.
> For implementation changes, modify the code repository directly.
