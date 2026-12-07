# Compose deployment

Run Docker with Linux containers and Compose. From the repository root create an ignored `.env` file with distinct random `DB_PASSWORD` and `POSTGRES_PASSWORD` values. The application role uses the first password and the database bootstrap and migration role uses the second. For a fresh installation the following PowerShell commands create the file without printing credentials or overwriting an existing configuration.

```powershell
if (Test-Path -LiteralPath .env) { throw 'Configure the existing .env file.' }
$appPassword = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
$adminPassword = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
[IO.File]::WriteAllLines((Join-Path (Get-Location) '.env'), @("DB_PASSWORD=$appPassword","POSTGRES_PASSWORD=$adminPassword"))
```

Optional variables include `CODEPULSE_PORT` (default 8080), `GITHUB_TOKEN`, `GEMINI_API_KEY` and `GEMINI_MODEL`. For a separate project use `docker compose -p NAME --env-file PATH` consistently.

```sh
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 180
docker compose ps -a
```

Open `http://localhost:8080` and register an account. The web gateway is bound to loopback. For remote users provide an HTTPS reverse proxy in front of the gateway. Production refresh cookies use Secure and SameSite=Strict. The deployment requires outbound access to pull images and install CodePulse dependencies during the build.

On first boot PostgreSQL creates the restricted application role. Alembic applies the schema before the API and worker start. The worker uses CPU, memory, process and temporary-filesystem limits. The API and worker reach GitHub, OSV and Gemini through the egress proxy. PostgreSQL and Redis stay on the internal network. Redis provides a deployment health signal. Job persistence uses PostgreSQL.

Check `/api/v1/health/ready` for database and Redis status and `/api/v1/health/metrics` for process counters. Use `docker compose logs api worker migrate` to trace a request or scan by its ID. `docker compose stop` stops services and preserves stored scans. Back up PostgreSQL before applying future migrations. Bootstrap environment passwords initialize a fresh volume. Rotating credentials for an existing volume also requires updating the corresponding database roles.
