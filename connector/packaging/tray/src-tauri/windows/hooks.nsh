; The installer's hooks (Tauri `bundle.windows.nsis.installerHooks`).
;
; The console backup (F118): the installed folder, which holds dmw-connector.exe, goes on the
; user's PATH after installing and comes off it before uninstalling, as command-line tools'
; installers do. The connector edits the value itself (`__user-path`, connector/src/packaged/userPath.ts):
; it reads and writes it whole and keeps its type, which NSIS's own strings can't promise for a long
; PATH. Then consoles opened from now on are told the environment changed.
;
; Before its files are replaced or removed, this installation's tray and every connector process
; it runs end (#294, stop-installed.ps1): Tauri's own check ends the tray alone, and an old
; connector would otherwise keep running beside the new version, or keep its file in use.

!include WinMessages.nsh

; Read here, outside a macro, where it names this file's folder.
!define DMW_HOOKS_FOLDER "${__FILEDIR__}"

!macro DMW_STOP_INSTALLED
  InitPluginsDir
  File "/oname=$PLUGINSDIR\stop-installed.ps1" "${DMW_HOOKS_FOLDER}\stop-installed.ps1"
  nsExec::Exec '"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "$PLUGINSDIR\stop-installed.ps1" -InstallDir "$INSTDIR"'
  Pop $0
!macroend

!macro NSIS_HOOK_PREINSTALL
  !insertmacro DMW_STOP_INSTALLED
!macroend

!macro NSIS_HOOK_POSTINSTALL
  nsExec::Exec '"$INSTDIR\dmw-connector.exe" __user-path add "$INSTDIR"'
  Pop $0
  SendMessage ${HWND_BROADCAST} ${WM_SETTINGCHANGE} 0 "STR:Environment" /TIMEOUT=5000
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  !insertmacro DMW_STOP_INSTALLED
  nsExec::Exec '"$INSTDIR\dmw-connector.exe" __user-path remove "$INSTDIR"'
  Pop $0
  SendMessage ${HWND_BROADCAST} ${WM_SETTINGCHANGE} 0 "STR:Environment" /TIMEOUT=5000
!macroend
