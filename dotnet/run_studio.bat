@echo off
REM GCSAR - NASA POWER correction tool. Requires the .NET 8 SDK.
cd /d "%~dp0"
dotnet run -c Release --project GCSAR.ClimateCorrection.Studio
pause
