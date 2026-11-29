Set shell = CreateObject("WScript.Shell")
Set fs = CreateObject("Scripting.FileSystemObject")
folder = fs.GetParentFolderName(WScript.ScriptFullName)
candidates = Array( _
  shell.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\GIMP 3\bin\pythonw.exe", _
  shell.ExpandEnvironmentStrings("%ProgramFiles%") & "\GIMP 3\bin\pythonw.exe", _
  shell.ExpandEnvironmentStrings("%ProgramFiles(x86)%") & "\GIMP 3\bin\pythonw.exe")
python = ""
For Each candidate In candidates
  If python = "" And fs.FileExists(candidate) Then python = candidate
Next
If python = "" Then
  MsgBox "Nie znaleziono GIMP 3 (pythonw.exe). Zainstaluj GIMP 3.", vbExclamation, "GIMP Prosty"
  WScript.Quit 1
End If
shell.Run Chr(34) & python & Chr(34) & " " & Chr(34) & folder & "\launch.py" & Chr(34), 0, False
