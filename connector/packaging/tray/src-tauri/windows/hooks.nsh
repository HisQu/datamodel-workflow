; The installer's hooks (Tauri `bundle.windows.nsis.installerHooks`).
;
; The console backup (F118): the installed folder, which holds dmw-connector.exe, goes on the
; user's PATH after installing and comes off it before uninstalling, as command-line tools'
; installers do. The connector edits the value itself (`__user-path`, connector/src/packaged/userPath.ts):
; it reads and writes it whole and keeps its type, which NSIS's own strings can't promise for a long
; PATH. Then consoles opened from now on are told the environment changed.
;
; Uninstalling with the application data (C1-I2, C1-P6; docs/connector-release.md RE-4): the box
; "Delete the application data" of Tauri's uninstaller, or /DELETEAPPDATA on an unattended
; uninstall's command line, and never in an update (/UPDATE, which the tray's updater passes).
; Then, before Tauri's section removes anything:
; 1. the tray stops, through Tauri's own check of its exact file (Windows' Restart Manager, which
;    asks the person first unless the uninstall is silent or passive). Its connector then stops
;    itself and its agents' processes, as it does whenever its tray goes (connector/src/cli/trayChannel.ts);
; 2. the uninstall waits up to 30 s until no process runs this installation's dmw-connector.exe.
;    One that keeps running, such as a `dmw-connector run` in a terminal, is never stopped here;
; 3. the tray's erase mode (src-tauri/src/uninstall.rs) turns off the start at sign-in and has the
;    connector erase this installation (`dmw-connector forget --installation`, its one eraser),
;    reads its outcome and tells the person what stays and how to finish.
; The uninstall goes on only when that erase finished. Otherwise it stops here: the program, its
; PATH entry and its uninstall entry stay, so that uninstalling again can finish. Tauri's section
; then removes the program and, with the box ticked, the tray's own folders (de.hisqu.dmw.connector).
; This hook knows no file, key or folder of the connector's data: the connector does.

!include WinMessages.nsh

; How long the uninstall waits for this installation's connector to end, in steps of 0.5 s.
!define DMW_CONNECTOR_WAIT_STEPS 60

!macro NSIS_HOOK_POSTINSTALL
  nsExec::Exec '"$INSTDIR\dmw-connector.exe" __user-path add "$INSTDIR"'
  Pop $0
  SendMessage ${HWND_BROADCAST} ${WM_SETTINGCHANGE} 0 "STR:Environment" /TIMEOUT=5000
!macroend

; Sets $R8 to 0 only once Windows' Restart Manager, asked about the exact file
; $INSTDIR\dmw-connector.exe as Tauri's CheckIfAppIsRunning asks about the tray's, answers that no
; process runs it; else 1. A question that fails counts as running (fail closed): a connector
; program that holds no lock, such as a `forget` waiting at its question, is still found no other way.
!macro DMW_CONNECTOR_PROGRAM_RUNS
  StrCpy $R8 1
  !insertmacro RestartManager_StartSession $R7
  ${If} $R7 != ""
    !insertmacro RestartManager_RegisterFile $R7 "$INSTDIR\dmw-connector.exe"
    ${If} $0 = 0
      System::Call 'RSTRTMGR::RmGetList(p R7, *i .r1, *i .r2, p 0, *i .r3) i .r0'
      ${IfThen} $0 = 0 ${|} StrCpy $R8 0 ${|}
    ${EndIf}
    !insertmacro RestartManager_EndSession $R7
  ${EndIf}
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  ClearErrors
  ${GetOptions} $CMDLINE "/DELETEAPPDATA" $R9
  ${IfNot} ${Errors}
    StrCpy $DeleteAppDataCheckboxState 1
  ${EndIf}
  ${If} $DeleteAppDataCheckboxState = 1
  ${AndIf} $UpdateMode <> 1
    !insertmacro CheckIfAppIsRunning "$INSTDIR\${MAINBINARYNAME}.exe" "${PRODUCTNAME}"
    StrCpy $R9 0
    ${Do}
      !insertmacro DMW_CONNECTOR_PROGRAM_RUNS
      ${If} $R8 = 0
      ${OrIf} $R9 >= ${DMW_CONNECTOR_WAIT_STEPS}
        ${ExitDo}
      ${EndIf}
      Sleep 500
      IntOp $R9 $R9 + 1
    ${Loop}
    StrCpy $R9 ""
    ${If} ${Silent}
    ${OrIf} $PassiveMode = 1
      StrCpy $R9 "$R9 --unattended"
    ${EndIf}
    ${If} $R8 = 1
      StrCpy $R9 "$R9 --connector-still-runs"
    ${EndIf}
    ClearErrors
    ExecWait '"$INSTDIR\${MAINBINARYNAME}.exe" --erase-installation$R9' $R8
    ${If} ${Errors}
      StrCpy $R8 1
    ${EndIf}
    ${If} $R8 <> 0
      SetErrorLevel $R8
      Abort
    ${EndIf}
  ${EndIf}
  nsExec::Exec '"$INSTDIR\dmw-connector.exe" __user-path remove "$INSTDIR"'
  Pop $0
  SendMessage ${HWND_BROADCAST} ${WM_SETTINGCHANGE} 0 "STR:Environment" /TIMEOUT=5000
!macroend
