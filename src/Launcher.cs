using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Reflection;
using System.Windows.Forms;
using System.Threading;
[assembly: AssemblyTitle("AX_TEAM_AX")]
[assembly: AssemblyVersion("1.0.0.0")]
class Launcher {
 [STAThread] static void Main() {
 try {
  string dir=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"AX_TEAM_AX-App-Data");
  string runtime=Path.Combine(dir,"ax-runtime-20261221d");
  Directory.CreateDirectory(dir);
  using(var guard=new FileStream(Path.Combine(dir,"running.lock"),FileMode.OpenOrCreate,FileAccess.Write,FileShare.None)){
   if (!File.Exists(Path.Combine(runtime,"installed"))) {
    Directory.CreateDirectory(runtime);
    using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("runtime.zip"))
    using(var zip=new ZipArchive(stream,ZipArchiveMode.Read)){
     foreach(var item in zip.Entries) {
      string path=Path.Combine(runtime,item.FullName);
      Directory.CreateDirectory(Path.GetDirectoryName(path));
      item.ExtractToFile(path,true);
     }
    }
    File.WriteAllText(Path.Combine(runtime,"installed"),"1");
   }
   using(var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream("app.zip"))
   using(var zip=new ZipArchive(stream,ZipArchiveMode.Read)){
    foreach(var item in zip.Entries) {
     bool settings=item.Name.EndsWith(".json");
     string path=Path.Combine(settings?dir:runtime,item.Name);
     if(!settings || !File.Exists(path))item.ExtractToFile(path,true);
    }
   }
   var start=new ProcessStartInfo(Path.Combine(runtime,"pythonw.exe"),"-E -s -B app.py");
   start.UseShellExecute=false;
   start.CreateNoWindow=true;
   start.WorkingDirectory=runtime;
   start.EnvironmentVariables["TCL_LIBRARY"]="tcl/tcl8.6";
   start.EnvironmentVariables["TK_LIBRARY"]="tcl/tk8.6";
   start.EnvironmentVariables.Remove("NODE_OPTIONS");
   start.EnvironmentVariables.Remove("NODE_PATH");
   using(var proc=Process.Start(start)){
    proc.WaitForExit();
    if(proc.ExitCode!=0)MessageBox.Show("Ошибка запуска. Проверьте журнал в AX_TEAM_AX-App-Data.","AX_TEAM_AX");
   }
  }
 }catch(Exception e){MessageBox.Show("Проверьте, что приложение ещё не запущено и папка доступна для записи.\n"+e.Message,"AX_TEAM_AX");}
 }
}
