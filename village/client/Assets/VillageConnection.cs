using System;
using System.Diagnostics;
using System.IO;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;

// One outstanding observation. Discard expired responses and never queue movements.
public sealed class VillageConnection : IDisposable {
 public volatile string status="Connecting";
 public volatile int latency;
 public sealed class Packet {public string data; public long time; public int tick;}
 Packet pending,answer;
 volatile bool stop;
 volatile Process active;
 readonly string host;
 static long Now(){return Stopwatch.GetTimestamp()*1000/Stopwatch.Frequency;}
 public static bool Valid(string h){return h!=null&&Regex.IsMatch(h,@"\A(?:[a-zA-Z0-9_][a-zA-Z0-9_.-]*@)?[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}\z");}
 public VillageConnection(string target){
  if(!Valid(target))throw new ArgumentException("Invalid SSH target");
  host=target;
  new Thread(Run){IsBackground=true}.Start();
 }
 public void Send(int tick,string json){Interlocked.Exchange(ref pending,new Packet{tick=tick,data=json,time=Now()});}
 public Packet Receive(){
  var p=Interlocked.Exchange(ref answer,null);
  return p!=null&&Now()-p.time<300?p:null;
 }
 static void Close(Process p){try{if(p!=null&&!p.HasExited)p.Kill();}catch(Exception){}}
 public void Dispose(){stop=true;Close(active);}
 void Run(){
  while(!stop){
   string error="";
   try{
    status="Connecting to "+host;
    var info=new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"OpenSSH","ssh.exe"),
     "-T -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=6 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 "+host+" \"cd ~/kev-unity && python3 -u link.py worker\""){
      CreateNoWindow=true,UseShellExecute=false,RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true};
    using(var proc=new Process{StartInfo=info}){
     proc.ErrorDataReceived+=(o,e)=>{if(!string.IsNullOrEmpty(e.Data))error=e.Data.Substring(0,Math.Min(140,e.Data.Length));};
     proc.Start();active=proc;
     try{
      proc.BeginErrorReadLine();
      proc.StandardInput.AutoFlush=true;
      bool first=true;
      while(!stop&&!proc.HasExited){
       var p=Interlocked.Exchange(ref pending,null);
       if(p==null||Now()-p.time>250){Thread.Sleep(10);continue;}
       proc.StandardInput.WriteLine(p.data);
       var read=proc.StandardOutput.ReadLineAsync();
       if(!read.Wait(first?30000:5000))throw new TimeoutException("Kev timed out");
       first=false;
       var line=read.Result;
       if(line==null){proc.WaitForExit(300);break;}
       latency=(int)(Now()-p.time);
       p.data=Unwrap(line,p.tick);
       if(latency>=300){status="Slow response";continue;}
       Interlocked.Exchange(ref answer,p);
       status="Connected";
      }
     }finally{Close(proc);active=null;}
    }
   }catch(Exception ex){if(error=="")error=ex.Message;}
   status="Retry in 5s  "+(error==""?"Disconnected":error);
   for(int i=0;i<50&&!stop;i++)Thread.Sleep(100);
  }
 }
 public static string Unwrap(string line,int tick){
  int comma=line.IndexOf(',');
  if(!line.StartsWith("[")||!line.EndsWith("]")||comma<2||line.Substring(1,comma-1).Trim()!=tick.ToString())throw new InvalidDataException("Invalid response tick");
  var data=line.Substring(comma+1,line.Length-comma-2).Trim();
  if(!data.StartsWith("{")||!data.EndsWith("}"))throw new InvalidDataException("Invalid command");
  return data;
 }
}
