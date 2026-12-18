# Live cloud scans (read-only)

Jasmora finds AI agents in your cloud accounts and what data each one can reach.
**Read-only:** it only lists and reads settings (List / Get / Describe / getIamPolicy). It never changes anything.
**Credentials never go into this repo**: each cloud uses its own login on your laptop.

Install once (backend window, backend `.venv` on): `pip install -r requirements-cloud.txt`

| Cloud | Log in (once) | What is scanned | Least privilege |
|---|---|---|---|
| AWS | profile `jasmora` in `%USERPROFILE%\.aws\credentials`, then `$env:AWS_PROFILE="jasmora"` | Bedrock agents, Lambda functions that can call Bedrock, SageMaker endpoints, their IAM roles, S3 bucket tags | `docs/cloud_readonly_policy.json` |
| Azure | `az login` (optional `$env:AZURE_SUBSCRIPTION_ID`) | Azure OpenAI / AI services, Azure ML workspaces, their managed identity, role assignments, storage account tags | **Reader** on the subscription |
| GCP | `gcloud auth application-default login`, `$env:GCP_PROJECT="<project id>"` | Vertex AI endpoints + agents, project IAM, BigQuery dataset access, bucket IAM | **Viewer** (+ BigQuery Metadata Viewer) |

Run (from `backend`):
```
python -m cloud.scan --mode live --clouds aws        # or azure, gcp, or aws,azure,gcp
```
Anything Jasmora is not allowed to read is listed as `note: ... skipped (AccessDenied)`; the rest still works.
To load the result into the console: `POST /cloud/scan {"mode":"live","clouds":["aws"]}` with the ADMIN token
(the backend window must have the same cloud login).

## Make something to find (FAKE resources only, free tier)

A data store marked sensitive = tag/label `sensitivity` = `high`, or a name with kyc / customer / payroll / salary.

- **AWS:** S3 bucket `jas-customer-kyc-<yourname>` (tag `sensitivity=high`); an IAM role for Lambda with an inline
  policy allowing `bedrock:InvokeModel` on `*` and `s3:*` on that bucket (no `owner` tag); a small Python Lambda
  using that role. Expected: risk 5 (wildcard, sensitive data, write, no owner).
- **Azure:** storage account `jascustomerdata<n>` (tag `sensitivity=high`); an Azure AI **Language** resource (free F0)
  with **system-assigned identity ON**; give that identity *Storage Blob Data Contributor* on the storage account.
  Expected: data write + sensitive data (+ public network if left Enabled, + no owner tag).
- **GCP:** BigQuery dataset `customers` (label `sensitivity=high`); a service account `vertex-bot`;
  give it BigQuery Data Viewer on the dataset and **Editor** on the project; a Vertex AI endpoint
  (no model needed) — or deploy a small model using `vertex-bot`. Expected: admin role + sensitive data.

Delete the fake resources after the demo.
