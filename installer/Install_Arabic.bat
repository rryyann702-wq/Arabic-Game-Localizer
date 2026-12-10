@echo off
chcp 65001 >nul
title Arabic Game Localizer
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0data\patcher.ps1" install
