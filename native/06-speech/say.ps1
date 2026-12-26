Add-Type -AssemblyName System.Speech
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice.SelectVoice('Microsoft Heami Desktop')
$format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$rows=Get-Content -LiteralPath script.json -Raw -Encoding utf8 | ConvertFrom-Json
foreach($row in $rows){
    $voice.Rate=$row.rate
    $voice.SetOutputToWaveFile((Join-Path (Get-Location) $row.name),$format)
    $voice.Speak($row.text)
    $voice.SetOutputToNull()
}
$voice.Dispose()
