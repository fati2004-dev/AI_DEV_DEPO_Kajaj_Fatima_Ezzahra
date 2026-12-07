# Mesures du TP6 (T3 a T7) pour docs/RAPPORT_TP6.md.
# Usage, a la racine du depot, Docker Desktop demarre ("Engine running") :
#   powershell -ExecutionPolicy Bypass -File scripts\mesures_tp6.ps1
# La sortie est aussi ecrite dans etapes\mesures.log (ignore par Git).
# Le script restaure toujours .dockerignore, api\main.py et requirements-api.txt.

$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot -Parent)
$journal = "etapes\mesures.log"
New-Item -ItemType Directory -Force etapes | Out-Null
"Mesures TP6 - $(Get-Date -Format s)" | Set-Content $journal -Encoding utf8

function Noter($texte) { Write-Host $texte; Add-Content $journal $texte -Encoding utf8 }
function Duree($bloc) { [Math]::Round((Measure-Command $bloc).TotalSeconds, 1) }
function Contexte($fichier, $tag) {
    $lignes = cmd /c "docker build --no-cache -f $fichier -t $tag . --progress=plain 2>&1"
    ($lignes | Select-String "transferring context" | Select-Object -Last 1).Line
}
function Taille($tag) { docker image ls $tag --format "{{.Size}}" }

$sauvegardes = @{}
foreach ($f in @(".dockerignore", "api\main.py", "requirements-api.txt")) {
    $sauvegardes[$f] = [IO.File]::ReadAllBytes((Join-Path $PWD.Path $f))
}
try {
    docker info --format "{{.ServerVersion}}" 2>$null | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Docker n est pas demarre (Engine running ?)" }
    Noter "Docker $(docker version --format '{{.Server.Version}}')"

    # --- T3 : contexte sans puis avec .dockerignore --------------------------------------
    Remove-Item .dockerignore
    Noter "T3 contexte SANS .dockerignore : $(Contexte 'etapes\Dockerfile.v1' 'sentiment-api:v1')"
    $contenu = docker run --rm --entrypoint sh sentiment-api:v1 -c "ls -a /app | tr '\n' ' '"
    Noter "T3 contenu de /app (v1 sans .dockerignore) : $contenu"
    [IO.File]::WriteAllBytes((Join-Path $PWD.Path ".dockerignore"), $sauvegardes[".dockerignore"])
    Noter "T3 contexte AVEC .dockerignore : $(Contexte 'etapes\Dockerfile.v1' 'sentiment-api:v1')"
    docker image prune -f | Out-Null

    # --- T4 : version 1 -------------------------------------------------------------------
    Noter "T4 taille v1 : $(Taille 'sentiment-api:v1')"
    Noter "T4 couches v1 :"
    docker history sentiment-api:v1 --format "  {{.Size}}`t{{.CreatedBy}}" | Select-Object -First 6 |
        ForEach-Object { Noter $_.Substring(0, [Math]::Min(110, $_.Length)) }
    Noter "T4 v1 rebuild sans changement : $(Duree { cmd /c "docker build -f etapes\Dockerfile.v1 -t sentiment-api:v1 . >NUL 2>&1" }) s"
    Add-Content api\main.py "# test du cache"
    Noter "T4 v1 apres modification de api/main.py : $(Duree { cmd /c "docker build -f etapes\Dockerfile.v1 -t sentiment-api:v1 . >NUL 2>&1" }) s"
    [IO.File]::WriteAllBytes((Join-Path $PWD.Path "api\main.py"), $sauvegardes["api\main.py"])

    # --- T5 : version 2 -------------------------------------------------------------------
    Noter "T5 v2 a froid (--no-cache) : $(Duree { cmd /c "docker build --no-cache -f etapes\Dockerfile.v2 -t sentiment-api:v2 . >NUL 2>&1" }) s"
    Add-Content api\main.py "# test du cache"
    $sortie = $null
    $t = Duree { $script:sortie = cmd /c "docker build -f etapes\Dockerfile.v2 -t sentiment-api:v2 . --progress=plain 2>&1" }
    $cache = ($sortie | Select-String "pip install" | Select-String "CACHED" | Measure-Object).Count -gt 0
    Noter "T5 v2 apres modification de api/main.py : $t s (pip install CACHED : $cache)"
    [IO.File]::WriteAllBytes((Join-Path $PWD.Path "api\main.py"), $sauvegardes["api\main.py"])
    Add-Content requirements-api.txt "# test"
    Noter "T5 v2 apres modification de requirements-api.txt : $(Duree { cmd /c "docker build -f etapes\Dockerfile.v2 -t sentiment-api:v2 . >NUL 2>&1" }) s"
    [IO.File]::WriteAllBytes((Join-Path $PWD.Path "requirements-api.txt"), $sauvegardes["requirements-api.txt"])
    cmd /c "docker build -f etapes\Dockerfile.v2 -t sentiment-api:v2 . >NUL 2>&1"
    Noter "T5 taille v2 : $(Taille 'sentiment-api:v2')"

    # --- T7 : version 3 (deux etapes) -----------------------------------------------------
    Noter "T7 v3 a froid : $(Duree { cmd /c "docker build -f Dockerfile -t sentiment-api:v3 . >NUL 2>&1" }) s"
    Noter "T7 taille v3 : $(Taille 'sentiment-api:v3')"
    Noter "T7 couches v3 :"
    docker history sentiment-api:v3 --format "  {{.Size}}`t{{.CreatedBy}}" | Select-Object -First 8 |
        ForEach-Object { Noter $_.Substring(0, [Math]::Min(110, $_.Length)) }
    Noter "Images :"
    docker image ls sentiment-api --format "  {{.Tag}}`t{{.Size}}" | ForEach-Object { Noter $_ }
}
finally {
    foreach ($f in $sauvegardes.Keys) { [IO.File]::WriteAllBytes((Join-Path $PWD.Path $f), $sauvegardes[$f]) }
    Write-Host "Fichiers restaures. Journal : $journal"
}
