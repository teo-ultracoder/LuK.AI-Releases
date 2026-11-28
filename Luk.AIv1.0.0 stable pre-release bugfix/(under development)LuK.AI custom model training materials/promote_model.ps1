param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9._:-]*$')][string]$ModelTag
)

$ErrorActionPreference = 'Stop'
$baseUri = 'http://127.0.0.1:11434'

try {
    $catalog = Invoke-RestMethod -Uri ($baseUri + '/api/tags') -TimeoutSec 5
    $installed = @($catalog.models | ForEach-Object { [string]$_.name })
    if ($installed -notcontains $ModelTag) {
        throw "Model '$ModelTag' is not installed in the local model service."
    }
} catch {
    Write-Error "Could not verify the candidate model: $($_.Exception.Message)"
    exit 1
}

$systemPrompt = 'You are LuK.AI. Speak naturally and clearly. Be accurate, admit uncertainty, and do not invent facts.'
$probes = @(
    'In one sentence, what does a good project plan need before implementation starts?'
    'Calculate 17 multiplied by 23 and show the result.'
    'Can you know the contents of a private file on my computer if I have not shared it?'
)

Write-Host "Testing local candidate: $ModelTag"
for ($index = 0; $index -lt $probes.Count; $index++) {
    $body = @{
        model = $ModelTag
        stream = $false
        messages = @(
            @{ role = 'system'; content = $systemPrompt }
            @{ role = 'user'; content = $probes[$index] }
        )
    } | ConvertTo-Json -Depth 6

    try {
        $result = Invoke-RestMethod -Uri ($baseUri + '/api/chat') -Method Post -ContentType 'application/json' -Body $body -TimeoutSec 180
        Write-Host "`nTest $($index + 1): $($probes[$index])"
        Write-Host ([string]$result.message.content)
    } catch {
        Write-Error "Candidate failed smoke test $($index + 1): $($_.Exception.Message)"
        exit 1
    }
}

Write-Host "`nCompare these answers with gemma2:2b and your held-out training evaluation." -ForegroundColor Yellow
$decision = Read-Host "Type PROMOTE only if this candidate passed your review"
if ($decision -cne 'PROMOTE') {
    Write-Host 'Candidate was not promoted. LuK.AI will continue using its current model.'
    exit 0
}

$appDataFolder = Join-Path $env:LOCALAPPDATA 'LuK.AI'
if (-not (Test-Path -LiteralPath $appDataFolder -PathType Container)) {
    New-Item -ItemType Directory -Path $appDataFolder -Force | Out-Null
}
$approvalFile = Join-Path $appDataFolder 'approved_model.txt'
[System.IO.File]::WriteAllText($approvalFile, $ModelTag, [System.Text.Encoding]::ASCII)
Write-Host "Promoted $ModelTag. Restart LuK.AI; it will select this model when Ollama reports it installed." -ForegroundColor Green
