# Secrets

The API has one secret and one certificate. Both live in Azure Key Vault, not
in `api/.env`, git, Terraform state or container images.

| In Key Vault | Used for | Required |
|---|---|---|
| secret `neo4j-password` | `NEO4J_PASSWORD`, the database | yes |
| certificate `graph-api-cert` | sign-in to Microsoft Graph (invitations, account changes) | for account management |

Everything else in `.env` is configuration, not a secret.

## How the API reads them

At startup, if `KEY_VAULT_URL` is set, the API reads exactly these secrets with
`DefaultAzureCredential`: your `az login` locally, the app's managed identity in
Azure. Key Vault values win over `.env`. If the vault cannot be reached, access
is denied or `neo4j-password` is missing, the API does not start and the error
names the vault and the secret (never a value). The scripts in `api/scripts`
read them the same way.

Without `KEY_VAULT_URL` the API reads `NEO4J_PASSWORD` from `.env` (offline
work); account management then answers "Invitations are not set up correctly".
Tests always run without Key Vault.

## The Graph certificate

User accounts live in the External ID tenant; the managed identities in the home
tenant. Entra does not accept a managed identity as credential for an app in
another tenant (`AADSTS700236`), so the API signs in to Graph with a certificate:

- Terraform creates `graph-api-cert` in Key Vault: self-signed, RSA 2048,
  **key not exportable**, valid 12 months. The private key never leaves the
  vault; Terraform state holds only the public part and the thumbprint.
- The API writes a short sign-in token (client assertion), Key Vault signs it
  with that key, Entra exchanges it for a Graph token (about once an hour).
  Same method locally (`az login`) and in Azure (managed identity).
- Only the **public** certificate is uploaded to the API app registration. It
  is not a secret.

### Once a year: upload the renewed certificate

Key Vault renews the certificate 30 days before it expires. Entra only accepts
it once the new public part is uploaded; until then the API keeps using the
previous version, and Admin → Maintenance shows a warning with the new
thumbprint. Steps (about 2 minutes):

```bash
VAULT=$(terraform -chdir=infra/envs/dev output -raw key_vault_name)
az keyvault certificate download --vault-name "$VAULT" -n graph-api-cert \
  -f graph-api-cert.cer -e DER
openssl x509 -inform DER -in graph-api-cert.cer -noout -fingerprint -sha1 -enddate
```

1. entra.microsoft.com → switch to the External ID tenant → App registrations →
   **Interview Prep API** → Certificates & secrets → Certificates → Upload
   certificate → the `.cer` file, description `graph-api-cert <year>`.
2. Check the portal thumbprint equals the `openssl` fingerprint (without colons).
3. Reload Admin → Maintenance: the new thumbprint shows as in use.
4. After the old version has expired, delete it from the app registration.

## Who can do what

The vault uses Entra ID roles only (no access policies, no keys), created by
Terraform in `infra/envs/dev`:

- You (`owner_object_id`): **Key Vault Secrets Officer** (set and read
  secrets), **Key Vault Certificates Officer** (create and renew certificates)
  and **Key Vault Crypto User** on the certificate's key (sign locally).
- The API's managed identity (Container Apps): **Key Vault Secrets User** (read
  secrets), **Key Vault Crypto User** on the `graph-api-cert` key only (sign)
  and **Key Vault Certificate User** on that certificate only (read the public
  part and its versions).

New role assignments can take a few minutes before they work.

## Setting or changing a secret

Terraform never holds the values. Set them with the Azure CLI: the value is
typed at a hidden prompt (not in the shell history), passed through a private
temporary file (not visible in the process list) and not printed (`-o none`).
In zsh:

```bash
VAULT=$(terraform -chdir=infra/envs/dev output -raw key_vault_name)
NAME=neo4j-password
read -rs "VALUE?Value for $NAME: "; echo
TMP=$(mktemp) && printf '%s' "$VALUE" > "$TMP" \
  && az keyvault secret set --vault-name "$VAULT" --name "$NAME" --file "$TMP" -o none
rm -f "$TMP"; unset VALUE
```

(bash: `read -rsp "Value for $NAME: " VALUE`.)

Check which secrets exist without showing values:

```bash
az keyvault secret list --vault-name "$VAULT" --query "[].name" -o tsv
```

After changing a secret, restart the API. Deleted secrets can be restored for
7 days (`az keyvault secret recover`); purge protection prevents wiping them
earlier.
