@echo off
chcp 65001 >nul
title Arabic Game Localizer - Uninstall
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0data\patcher.ps1" uninstall
