$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot

$mysql = Get-Command mysql -ErrorAction SilentlyContinue

if (-not $mysql) {
    $mysqlCandidates = Get-ChildItem "C:\Program Files\MySQL" -Filter mysql.exe -Recurse -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending

    if ($mysqlCandidates) {
        $mysql = $mysqlCandidates[0].FullName
    }
}

if (-not $mysql) {
    throw "MySQL 'mysql' command was not found. Install MySQL or add MySQL/bin to PATH."
}

if ($mysql -is [System.Management.Automation.ApplicationInfo]) {
    $mysqlExecutable = $mysql.Source
} elseif ($mysql -is [string]) {
    $mysqlExecutable = $mysql
} else {
    $mysqlExecutable = $mysql.Path
}

$dbUser = Read-Host "MySQL username (default: root)"
if ([string]::IsNullOrWhiteSpace($dbUser)) {
    $dbUser = "root"
}

$dbPasswordSecure = Read-Host "MySQL password" -AsSecureString
$dbPassword = [System.Net.NetworkCredential]::new('', $dbPasswordSecure).Password

@(
    "DB_HOST=localhost",
    "DB_PORT=3306",
    "DB_USER=$dbUser",
    "DB_PASSWORD=$dbPassword",
    "DB_NAME=supermarket"
) | Set-Content -Path "$PSScriptRoot\.env" -Encoding UTF8

Write-Host "Importing schema.sql..." -ForegroundColor Cyan
Get-Content "$PSScriptRoot\schema.sql" -Raw |
    & $mysqlExecutable "-u$dbUser" "-p$dbPassword" "--default-character-set=utf8mb4"
if ($LASTEXITCODE -ne 0) {
    throw "Schema import failed. Check the MySQL username/password."
}

Write-Host "Schema imported successfully." -ForegroundColor Green

$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    $python = "python"
}

Write-Host "Creating admin account..." -ForegroundColor Cyan
& $python "$PSScriptRoot\scripts\create_admin.py"
if ($LASTEXITCODE -ne 0) {
    throw "Admin account creation failed."
}

Write-Host "Setup complete. Run: python login.py" -ForegroundColor Green
