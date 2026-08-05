# GROOT v0.2 AAS Interoperability Profile

## Supported versions

| Component | Pinned version |
|---|---|
| AAS metamodel | IDTA-01001 3.2.0 |
| AASX package format | IDTA-01005 3.2.0 |
| Submodel template | IDTA 02003 Technical Data 2.0.1 |
| Repository implementation | Eclipse BaSyx AAS Environment 2.0.0-milestone-15 |

The normative metamodel schema is stored at `aas/schema/aas-v3.2.0.json`. Its source
URL and digest are in `aas/schema/manifest.json`.

## Validation sequence

1. Hash the received JSON or AASX bytes.
2. For AASX, validate OPC content types, the root `aasx-origin` relationship, and the
   origin-to-JSON `aas-spec` relationship.
3. Validate the environment with the IDTA 3.2.0 JSON Schema.
4. Require the IDTA 02003 semantic ID, version/revision 2.0 profile metadata, and a
   semantic ID on every candidate Property.
5. Store the validated shell and submodel in BaSyx.
6. Apply the exact versioned mapping catalog and retain unresolved or stale states.
7. Write only approved, identity-grounded assertions to TypeDB fact relations.
8. Regenerate Neo4j from the package hash and mapping version.

## Supported mapping slice

The v0.2 fixture maps NCM811-G2 across PLM, ERP, QMS, a document mention, and the AAS
global asset ID. The `specific-capacity` Property is governed. The supplier-internal
grade semantic ID is intentionally unknown and remains `unresolved`, demonstrating
the fail-closed path.

The fixture is synthetic regression data, not a live supplier statement.
