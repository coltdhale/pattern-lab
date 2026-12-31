using UnityEditor;
using UnityEditor.Build.Reporting;
using System;
using System.IO;
public static class VillageBuild {
 [MenuItem("Village/Build Windows")]
 public static void Build(){
  Directory.CreateDirectory("Player");
  var result=BuildPipeline.BuildPlayer(new[]{"Assets/Scenes/SampleScene.unity"},"Player/KevVillage.exe",BuildTarget.StandaloneWindows64,BuildOptions.None);
  if(result.summary.result!=BuildResult.Succeeded)throw new Exception("Windows build failed");
 }
}
