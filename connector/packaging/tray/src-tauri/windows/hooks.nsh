; The installer's hooks (Tauri `bundle.windows.nsis.installerHooks`).
;
; The console backup (F118): the installed folder, which holds dmw-connector.exe, goes on the
; user's PATH after installing and comes off it before uninstalling, as command-line tools'
; installers do. The connector edits the value itself (`__user-path`, connector/src/packaged/userPath.ts):
; it reads and writes it whole and keeps its type, which NSIS's own strings can't promise for a long
; PATH. Then consoles opened from now on are told the environment changed.

!include WinMessages.nsh

!macro NSIS_HOOK_POSTINSTALL
  nsExec::Exec '"$INSTDIR\dmw-connector.exe" __user-path add "$INSTDIR"'
  Pop $0
  SendMessage ${HWND_BROADCAST} ${WM_SETTINGCHANGE} 0 "STR:Environment" /TIMEOUT=5000
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  nsExec::Exec '"$INSTDIR\dmw-connector.exe" __user-path remove "$INSTDIR"'
  Pop $0
  SendMessage ${HWND_BROADCAST} ${WM_SETTINGCHANGE} 0 "STR:Environment" /TIMEOUT=5000
!macroend
