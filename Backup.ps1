# Read-only serial backup. Start at an idle MT7628 # prompt.
param(
    [Parameter(Mandatory)][ValidatePattern('^COM[0-9]+$')][string]$Port,
    [Parameter(Mandatory)][string]$OutputFile
)
$ErrorActionPreference='Stop'
$target=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputFile)
if(Test-Path -LiteralPath $target){throw 'Choose a new output path'}
$uart=[IO.Ports.SerialPort]::new($Port,57600,'None',8,'One')
$uart.ReadBufferSize=131072
$uart.WriteTimeout=1000
function Read-RouterPrompt {
    $watch=[Diagnostics.Stopwatch]::StartNew()
    $reply=''
    do {
        Start-Sleep -Milliseconds 60
        $reply+=$uart.ReadExisting()
        if($reply -match 'MT7628 #\s*$'){return $reply}
    } while($watch.Elapsed.TotalSeconds -lt 15)
    throw 'Prompt missing. Check the serial connection.'
}
$memory=[IO.MemoryStream]::new()
try {
    $uart.Open()
    Start-Sleep -Milliseconds 300
    if($uart.BytesToRead){throw 'Wait until U-Boot is idle'}
    $uart.Write([string][char]3)
    $null=Read-RouterPrompt
    $uart.Write('version'+[char]13)
    if((Read-RouterPrompt) -notmatch 'U-Boot 1\.1\.3'){throw 'Unexpected bootloader'}
    $retries=0
    while($memory.Length -lt 0x200000){
        $start=[int]$memory.Length
        $count=[Math]::Min(1024,((0x200000-$start) -shr 2))
        $command='md.l {0:x} {1:x}' -f (0xbc000000+$start),$count
        $uart.Write($command+[char]13)
        $reply=Read-RouterPrompt
        if(!$reply.Contains($command)){throw 'Command echo missing'}
        foreach($line in ($reply -split '[\r\n]+')){
            if($line -notmatch '^([0-9a-f]{8}): ([0-9a-f]{8} ){4}'){continue}
            if($Matches[1] -ne (0xbc000000+[int]$memory.Length).ToString('x8')){break}
            foreach($pos in 10,19,28,37){
                $word=[Convert]::ToUInt32($line.Substring($pos,8),16)
                $memory.Write([BitConverter]::GetBytes($word),0,4)
            }
        }
        if($memory.Length -eq $start+4*$count){$retries=0}
        elseif(++$retries -gt 10){throw 'Too many partial replies'}
        Write-Progress -Activity 'Reading 2 MiB SPI flash' -PercentComplete (100*$memory.Length/0x200000)
    }
    if($memory.Length -ne 0x200000){throw 'Unexpected size'}
    $file=[IO.File]::Open($target,[IO.FileMode]::CreateNew)
    try {$memory.WriteTo($file)} finally {$file.Dispose()}
    Get-FileHash -LiteralPath $target -Algorithm SHA256
} finally {
    $memory.Dispose()
    $uart.Dispose()
}
