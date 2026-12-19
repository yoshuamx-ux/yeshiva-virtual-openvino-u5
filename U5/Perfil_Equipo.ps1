$cpu = Get-CimInstance Win32_Processor | Select-Object Name, NumberOfCores, NumberOfLogicalProcessors
$gpu = Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion
$ram = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 2)
[ordered]@{ CPU = @($cpu); GPU = @($gpu); RAM_GiB = $ram; NPU= "Verificar en Administrador de tareas y en OpenVINO; no inferir ausencia"; SO = (Get-CimInstance Win32_OperatingSystem).Caption } | ConvertTo-Json -Depth 4
