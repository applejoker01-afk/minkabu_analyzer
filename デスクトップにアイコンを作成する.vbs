Set oWS = WScript.CreateObject("WScript.Shell")
sLinkFile = oWS.SpecialFolders("Desktop") & "\Minkabu_Analyzer.lnk"

Set oLink = oWS.CreateShortcut(sLinkFile)
Dim fso
Set fso = CreateObject("Scripting.FileSystemObject")
strPath = fso.GetParentFolderName(WScript.ScriptFullName)

oLink.TargetPath = strPath & "\run_analyzer.bat"
oLink.WorkingDirectory = strPath
oLink.WindowStyle = 1
oLink.Description = "Minkabu Analyzer Shortcut"

oLink.Save

MsgBox "Desktop shortcut created successfully!", 64, "Success"
