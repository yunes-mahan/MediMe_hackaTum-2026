# Deploying to Azure

The app runs on Azure Container Apps in Sweden Central, resource group
`rg-interview-prep-dev`, all defined in Terraform (`infra/envs/dev`,
`container_apps.tf`). Secrets stay in Key Vault (docs/secrets.md); every app
signs in to Azure with its own managed identity.

| What | Address / name |
|---|---|
| Starting page (share this) | `terraform output start_url` |
| Web app | `terraform output web_url` |
| API | `terraform output api_url` |
| Registry | `terraform output acr_name` |
| Nightly cleanup | job `caj-interview-prep-cleanup`, 02:00 UTC (03:00 winter / 04:00 summer in Germany) |

## How it runs

| Part | Size | Instances | Idle after |
|---|---|---|---|
| web | 0.25 vCPU / 0.5 GB | 0–2 | 5 min without requests |
| api | 0.5 vCPU / 1 GB | 0–1 | 15 min (so background research can finish) |
| cleanup job | 0.25 vCPU / 0.5 GB | once a night | – |

Both apps scale to zero. The starting page is a static file: it wakes both
apps and forwards to the web app once they answer. An open app tab keeps the
API awake (the notification bell checks every minute). Every cleanup run is
visible in Admin → Maintenance.

## Deploy a new version

Always pass the resource group and subscription: the Azure CLI may have a
different default configured (`az configure --list-defaults`).

```bash
cd ~/dev/interview-prep
TAG=$(git rev-parse --short HEAD)       # commit first, so the tag names the code
RG="rg-interview-prep-dev"; SUB="b77552dc-be0b-4676-8373-98fd6ff60759"
ACR=$(terraform -chdir=infra/envs/dev output -raw acr_name)
API_URL=$(terraform -chdir=infra/envs/dev output -raw api_url)

# API (runtime target: no Azure CLI inside), built in Azure for linux/amd64
az acr build -r "$ACR" -g "$RG" --subscription "$SUB" --platform linux/amd64 \
  --target runtime --image "interview-api:$TAG" ./api

# Web, with the Azure API address and the sign-in IDs written in at build time
az acr build -r "$ACR" -g "$RG" --subscription "$SUB" --platform linux/amd64 \
  --image "interview-web:$TAG" \
  --build-arg NEXT_PUBLIC_API_URL="$API_URL" \
  $(grep '^NEXT_PUBLIC_AUTH_' web/.env.local | sed 's/^/--build-arg /') \
  ./web
```

Then set `api_image` / `web_image` in `infra/envs/dev/terraform.tfvars` to the
new tag (only the one you rebuilt), and:

```bash
cd infra/envs/dev
terraform plan -out=deploy.tfplan      # expect only the changed app(s) and the job
terraform apply deploy.tfplan && rm deploy.tfplan
```

## Roll back

Set the image variable back to the previous tag (`az acr repository show-tags
-n "$ACR" --repository interview-api -o table` lists them) and plan/apply
again. No rebuild needed.

## Logs and checks

```bash
az containerapp logs show -n ca-interview-prep-api -g "$RG" --subscription "$SUB" --tail 100 --format text
az containerapp logs show -n ca-interview-prep-api -g "$RG" --subscription "$SUB" --follow --format text
curl "$API_URL/ready"                                  # {"status":"ok","neo4j":"ok"}

# Run the cleanup now and see the result
az containerapp job start -n caj-interview-prep-cleanup -g "$RG" --subscription "$SUB"
az containerapp job execution list -n caj-interview-prep-cleanup -g "$RG" --subscription "$SUB" -o table
```

Older logs are in the Log Analytics workspace `log-interview-prep-dev`
(30 days): portal → the container app → Monitoring → Logs.

## First-time setup (done once)

1. `terraform apply` with `api_image`/`web_image` empty: registry, identities, roles, environment, starting page.
2. External ID tenant, web app registration: add both `web_url` and
   `<web_url>/redirect.html` as Single-page application redirect URIs. The second
   is used when the sign-in renews itself in the background; without it the
   account fails to load after about an hour (`AADSTS50011`).
3. External ID tenant, API app registration: upload the public Graph
   certificate (docs/secrets.md, "The Graph certificate") and check the
   thumbprint equals `terraform output graph_cert_thumbprint`.
4. Build both images, set the tags, apply.

## Interview tip videos

Admins upload them in the app (Tips page, Admin → Videos, or the + in a
company's Practice page). They are stored privately in the `guide-videos`
container of the assets storage account and played through 2-hour read links.
Only MP4 files that can start playing before they are fully loaded are
accepted (index at the start, or fragmented MP4). Exporting such a file:

- HandBrake: preset "Fast 1080p30", tick **Web Optimized**.
- QuickTime: File → Export As → 1080p (the result is web-ready).
- ffmpeg: `ffmpeg -i in.mov -c:v libx264 -c:a aac -movflags +faststart out.mp4`

Uploads that were never confirmed are removed by the nightly cleanup after 24 hours.

## Costs

Pay per use: both apps cost nothing while scaled to zero, and Container Apps
has a monthly free allowance per subscription. Fixed costs are small: the
registry (Basic, a few euros a month), log ingestion and storage. The budget
alert on the resource group (`monthly_budget_eur`) emails at 50, 80 and 100 %.
Check real numbers in the portal: Cost Management → Cost analysis, scoped to
the resource group.

## Problems

| Problem | Cause and fix |
|---|---|
| `ResourceNotFound ... rg-…` with another group | A different default group in the Azure CLI; pass `-g` and `--subscription` |
| Sign-in fails on the Azure address | `web_url` missing as SPA redirect URI on the web app registration |
| "Could not load your account" after a while (`AADSTS50011`) | `<web_url>/redirect.html` missing as SPA redirect URI |
| "Invitations are not set up correctly" | Admin → Maintenance shows why: certificate not uploaded, Key Vault role missing, or `KEY_VAULT_URL` empty |
| Browser shows CORS errors | The web address is not in `CORS_ORIGINS` / `web_origins` |
| Changed a sign-in ID or the API address | Rebuild the web image: these are fixed at build time |
| First visit slow | Both apps were idle; the starting page waits for them |
