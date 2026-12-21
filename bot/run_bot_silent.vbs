' Тихий фоновый запуск Telegram-бота «Лаборатория Павла Галкина» (без окна консоли)
' Логи пишутся в bot\bot.log
Dim fso, sh, botDir, cmd
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
botDir = fso.GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = botDir
cmd = "pythonw.exe """ & botDir & "\bot.py"""
sh.Run cmd, 0, False
