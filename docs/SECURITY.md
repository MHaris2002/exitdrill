# Security and Privacy

## Development Policy

All public demonstrations and development tests must use
synthetic or appropriately authorised anonymised data.

## Data Protection

- Local-first processing.
- Data minimisation.
- No customer data committed to Git.
- No credentials or secrets stored in source code.
- No unnecessary external data transmission.
- Restricted access to recovery exports.
- Defined retention and deletion procedures.

## Application Security

- Validate uploaded file types and sizes.
- Reject malformed or unexpected input.
- Prevent unsafe execution of uploaded content.
- Avoid arbitrary user-generated code execution.
- Separate configuration from source code.
- Maintain dependency security checks.
- Record relevant assessment activity.

## Recovery Safety

- Simulations must not disable real business systems.
- Missing evidence must not be treated as successful recovery.
- Results must distinguish verified tasks from assumptions.
- Recovery exports must be protected before real customer
  data is supported.

## Deployment Policy

The public MVP will contain synthetic data only.

Production customer deployments require further security
review, authentication, access controls and appropriate
data protection arrangements.
