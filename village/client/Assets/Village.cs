using UnityEngine;
using System;

public partial class Village : MonoBehaviour {
 [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
 static void StartWorld(){new GameObject("Willow Vale").AddComponent<Village>();}
 [Serializable] public class ActionInput {public int seq; public float move,turn; public bool use,jump;}
 [Serializable] public class State {
  public int tick,stage,deliveries; public float x,z,yaw,range,bearing,front,left,right,grow;
  public bool grounded; public string goal,item,eventText;
 }
 State s=new State();
 ActionInput a=new ActionInput();
 string[] names={"LIBRARY","FARM","POST","MARKET"};
 string[] goals={"Read the planting guide","Plant a seed","Water the bed","Harvest the crop","Pack the harvest","Deliver the parcel"};
 string[] items={"Empty","Seed","Watering can","Empty","Produce","Parcel"};
 int[] stops={0,1,1,1,2,3};
 Vector3[] pos={new Vector3(-8,0,8),new Vector3(8,0,8),new Vector3(8,0,-8),new Vector3(-8,0,-8)};
 Color teal=new Color(.07f,.49f,.49f),gold=new Color(1,.62f,.15f),ink=new Color(.11f,.18f,.25f),cream=new Color(1,.91f,.7f),leaf=new Color(.20f,.53f,.28f);
 CharacterController body; Transform hero,head,plant,marker; Transform[] limbs=new Transform[4]; TextMesh[] signs=new TextMesh[4];
 Camera cam; int view=2,mode=2; float speedY,phase,ready,nextUse,pitch,yaw,nextRead;
 bool home,paused; string io="",target; bool settings,show=true; VillageConnection link;
 Transform Box(string name,Vector3 p,Vector3 size,Color color,bool solid=false,Transform parent=null,PrimitiveType shape=PrimitiveType.Cube){
  var g=GameObject.CreatePrimitive(shape);g.name=name;var t=g.transform;t.SetParent(parent,false);t.localPosition=p;t.localScale=size;
  g.GetComponent<Collider>().enabled=solid;g.GetComponent<Renderer>().material.color=color;return t;
 }
 void Start(){
  Application.runInBackground=true;target=Host();
  cam=Camera.main;if(!cam)cam=new GameObject("Viewer").AddComponent<Camera>();
  cam.clearFlags=CameraClearFlags.SolidColor;cam.backgroundColor=new Color(.54f,.8f,.94f);cam.nearClipPlane=.04f;
  RenderSettings.ambientMode=UnityEngine.Rendering.AmbientMode.Flat;RenderSettings.ambientLight=Color.white*.72f;
  if(!FindObjectOfType<Light>()){var sun=new GameObject("Sun").AddComponent<Light>();sun.type=LightType.Directional;sun.transform.rotation=Quaternion.Euler(50,-35,0);}
  Box("Meadow",Vector3.down*.25f,new Vector3(40,.5f,40),new Color(.48f,.71f,.36f),true);
  for(int i=0;i<4;i++){
   var p=pos[i];var outDir=p.normalized;var c=new[]{teal,leaf,new Color(.77f,.28f,.21f),gold}[i];
   Box("Lane",p*.5f,new Vector3(3,.025f,12),cream*.9f).rotation=Quaternion.LookRotation(outDir);
   var stall=new GameObject(names[i]).transform;stall.position=p;stall.rotation=Quaternion.LookRotation(-outDir);
   landmarks[i]=Box("Counter",new Vector3(0,.48f,0),new Vector3(3,.96f,1.5f),i==1?new Color(.4f,.24f,.14f):c,true,stall);
   for(int k=-1;k<=1;k+=2)Box("Oak",new Vector3(k*1.6f,1.5f,-.65f),new Vector3(.16f,3,.16f),ink,true,stall);
   for(int k=-4;k<=4;k++)Box("Awning",new Vector3(k*.45f,3,0),new Vector3(.45f,.26f,2.6f),k%2==0?c:cream,false,stall).localRotation=Quaternion.Euler(9,0,0);
   if(i==1){
    plant=new GameObject("Crop").transform;plant.position=p+Vector3.up;
    for(int k=-1;k<=1;k++)Box("Sprout",new Vector3(k*.6f,.45f,0),new Vector3(.43f,.9f,.43f),leaf,false,plant,PrimitiveType.Sphere);
   }else for(int k=-2;k<=2;k++)Box("Goods",new Vector3(k*.45f,1.25f,0),new Vector3(.36f,.56f,.56f),k%2==0?cream:gold,false,stall);
   var sign=new GameObject(names[i]).AddComponent<TextMesh>();sign.text=names[i];sign.anchor=TextAnchor.MiddleCenter;sign.fontSize=60;sign.characterSize=.068f;sign.color=ink;sign.transform.position=p+Vector3.up*3.75f;signs[i]=sign;
   var rot=Quaternion.Euler(0,90*i,0);
   Box("Fence",rot*new Vector3(0,.65f,19),new Vector3(38,1.3f,.28f),cream,true).rotation=rot;
   for(int j=-3;j<=3;j++){
    var b=rot*new Vector3(j*4,0,16+Mathf.Cos(j*3));
    Box("Trunk",b+Vector3.up,new Vector3(.6f,2,.6f),ink,true);
    Box("Crown",b+Vector3.up*3,new Vector3(3,3.6f,3),j%2==0?leaf:teal,false,null,PrimitiveType.Sphere);
   }
  }
  hero=new GameObject("Kev").transform;body=hero.gameObject.AddComponent<CharacterController>();body.height=1.9f;body.center=Vector3.up*.95f;body.radius=.36f;
  Box("Jacket",Vector3.up*1.02f,new Vector3(.58f,.71f,.39f),teal,false,hero);
  head=Box("Helmet",Vector3.up*1.65f,Vector3.one*.61f,gold,false,hero);
  Box("Visor",Vector3.forward*.47f,new Vector3(.86f,.45f,.14f),ink,false,head);
  for(int k=-1;k<=1;k+=2)Box("Eye",new Vector3(k*.2f,0,.55f),new Vector3(.1f,.18f,.04f),cream,false,head);
  for(int i=0;i<4;i++){
   bool arm=i<2;var t=limbs[i]=new GameObject("Joint").transform;t.SetParent(hero,false);t.localPosition=new Vector3((i%2==0?1:-1)*(arm?.4f:.16f),arm?1.3f:.69f,0);
   Box("Limb",Vector3.down*.32f,new Vector3(.2f,.64f,.24f),arm?gold:ink,false,t);
  }
  marker=Box("Goal",Vector3.zero,Vector3.one*.42f,gold);
  SetupSenses();SwitchDriver(2);
 }
 float Ray(float angle){
  RaycastHit hit;return Physics.Raycast(hero.position+Vector3.up*.65f,Quaternion.Euler(0,angle,0)*hero.forward,out hit,30,visible)?hit.distance:30;
 }
 void Observe(){
  Vector3 d=pos[stops[s.stage]]-hero.position;d.y=0;s.range=d.magnitude;s.bearing=Vector3.SignedAngle(hero.forward,d,Vector3.up);
  s.x=hero.position.x;s.z=hero.position.z;s.yaw=hero.eulerAngles.y;s.grounded=body.isGrounded;s.goal=goals[s.stage];s.item=items[s.stage];
  s.grow=Mathf.Max(0,ready-worldTime);s.front=Ray(0);s.left=Ray(-45);s.right=Ray(45);
 }
 void Use(){
  if(worldTime<nextUse)return;nextUse=worldTime+.45f;
  if(s.range>2.55f||Mathf.Abs(s.bearing)>50){s.eventText="Face the marked stall within 2.55 m";return;}
  if(s.grow>0){s.eventText="Growing...";return;}
  s.eventText=new[]{"Guide read. Plant, water, then harvest.","Seed planted","Watered","Crop harvested","Parcel packed","Delivery complete!"}[s.stage];
  if(s.stage==2)ready=worldTime+5;
  s.stage=(s.stage+1)%6;if(s.stage==0)s.deliveries++;
  home=s.stage!=2&&s.stage!=3;Observe();SaveBody();
 }
 ActionInput Demo(){
  Vector3 d=home?-hero.position:pos[stops[s.stage]]-hero.position;d.y=0;
  if(home&&d.magnitude<.45f){home=false;return new ActionInput();}
  float angle=Vector3.SignedAngle(hero.forward,d,Vector3.up);bool close=!home&&s.range<2;
  return new ActionInput{turn=Mathf.Clamp(angle/42,-1,1),move=!close&&Mathf.Abs(angle)<18?1:0,use=close&&Mathf.Abs(angle)<10&&s.grow<=0};
 }
 void OnApplicationQuit(){SaveBody();}
 void OnDestroy(){link?.Dispose();SaveBody();ReleaseSenses();Time.timeScale=1;}
 void Reconnect(){
  link?.Dispose();link=null;a=new ActionInput();io="";
  ResetMotion();
  if(mode==1&&!settings&&!paused&&VillageConnection.Valid(target))link=new VillageConnection(target);
 }
 void Bridge(){
  if(link==null)return;
  var packet=link.Receive();
  if(packet==null){
   if(Time.unscaledTime>=nextRead){
    nextRead=Time.unscaledTime+.19f;s.tick++;link.Send(s.tick,Frame());
   }
   return;
  }
  try{
   var cmd=JsonUtility.FromJson<ActionInput>(packet.data);
   if(cmd==null||!(Mathf.Abs(cmd.move)<=1&&Mathf.Abs(cmd.turn)<=1))throw new ArgumentException();
   if(cmd.seq<=applied)return;
   a=cmd;burst=.18f;io="";
  }catch(Exception){io="Rejected invalid input";}
 }
 void Update(){
  if(Input.GetKeyDown(KeyCode.F2)){Settings(!settings);}
  if(settings)return;
  if(Input.GetKeyDown(KeyCode.H))show=!show;
  if(Input.GetKeyDown(KeyCode.Alpha1))view=1;
  if(Input.GetKeyDown(KeyCode.Alpha2))view=2;
  if(Input.GetKeyDown(KeyCode.Alpha3)){view=3;yaw=cam.transform.eulerAngles.y;pitch=cam.transform.eulerAngles.x;}
  if(Input.GetKeyDown(KeyCode.P)){paused=!paused;Time.timeScale=paused?0:1;Reconnect();}
  if(Input.GetKeyDown(KeyCode.Tab)){if(mode==0)Settings(true);else SwitchDriver(mode==2?0:2);}
  if(paused||settings)return;
  if(mode==1 && burst<=0){
   Bridge();
   if(burst<=0)return;
  }
  float dt=Mathf.Min(.05f,Time.deltaTime);
  if(mode==1)dt=Mathf.Min(burst,dt);
  if(dt<=0)return;
  worldTime+=dt;
  EnvironmentStep();Observe();
  if(mode==0)a=Demo();
  if(mode==2)a=new ActionInput{turn=Input.GetAxisRaw("Horizontal"),move=Input.GetAxisRaw("Vertical"),jump=Input.GetKeyDown(KeyCode.Space),use=Input.GetKeyDown(KeyCode.E)};
  hero.Rotate(0,a.turn*150*dt,0);
  bool jumped=body.isGrounded&&a.jump;
  if(body.isGrounded)speedY=jumped?5:-2;
  speedY-=14*dt;
  var flags=body.Move((hero.forward*a.move*3.6f*(.55f+.45f*energy)*(1-.16f*rain)+Vector3.up*speedY)*dt);
  Exert(flags,jumped,dt);
  phase+=dt*10*Mathf.Abs(a.move);
  for(int i=0;i<4;i++)limbs[i].localRotation=Quaternion.Euler(Mathf.Sin(phase)*32*a.move*(i==0||i==3?1:-1),0,0);
  Observe();if(a.use)Use();a.use=a.jump=false;
  if(mode==1){
   burst-=dt;
   if(burst<=0){
    Mix();applied=a.seq;cached=null;nextRead=0;
    a=new ActionInput();
   }
  }
  if(mode==1&&Time.unscaledTime>=saveDue)SaveBody();
  plant.localScale=Vector3.one*(s.stage==2?.18f:s.stage==3?1-.8f*s.grow/5:0);
  marker.position=pos[stops[s.stage]]+Vector3.up*(4.6f+.15f*Mathf.Sin(worldTime*3));marker.Rotate(40*dt,60*dt,0);
 }
 void LateUpdate(){
  var t=cam.transform;head.gameObject.SetActive(view!=1);
  var eye=hero.position+Vector3.up*1.65f;
  if(view==1)t.SetPositionAndRotation(eye,hero.rotation);
  if(view==2){
   Vector3 offset=-hero.forward*5+Vector3.up*2.6f;RaycastHit hit;
   if(Physics.Raycast(eye,offset,out hit,offset.magnitude,visible))offset=offset.normalized*Mathf.Max(.4f,hit.distance-.2f);
   t.position=eye+offset;t.LookAt(eye+hero.forward*2);
  }
  if(view==3&&!settings){
   if(Input.GetMouseButton(1)){yaw+=Input.GetAxis("Mouse X")*3;pitch=Mathf.Clamp(pitch-Input.GetAxis("Mouse Y")*3,-88,88);}
   t.rotation=Quaternion.Euler(pitch,yaw,0);
   t.position+=(t.forward*Axis(KeyCode.I,KeyCode.K)+t.right*Axis(KeyCode.L,KeyCode.J)+Vector3.up*Axis(KeyCode.O,KeyCode.U))*Time.unscaledDeltaTime*9;
  }
  foreach(var sign in signs)sign.transform.rotation=t.rotation;
 }
 int Axis(KeyCode plus,KeyCode minus){return (Input.GetKey(plus)?1:0)-(Input.GetKey(minus)?1:0);}
 void OnGUI(){
  if(settings){
   GUILayout.BeginArea(new Rect(Screen.width/2-195,Screen.height/2-105,390,210),GUI.skin.box);
   GUILayout.Label("Valyria SSH target  /  user@hostname or SSH alias");
   target=GUILayout.TextField(target,200);
   GUILayout.Label("First confirmed command retires the old world. When Unity closes, Kev waits for this body.");
   GUI.enabled=VillageConnection.Valid(target);
   if(GUILayout.Button("Save and connect")){PlayerPrefs.SetString("kevHost",target);PlayerPrefs.Save();settings=false;paused=false;Time.timeScale=1;SwitchDriver(1);}
   GUI.enabled=true;
   if(GUILayout.Button("Cancel")){Settings(false);}
   GUILayout.EndArea();return;
  }
  if(!show)return;
  if(mode!=1)GUI.Box(new Rect(12,162,327,34),"F2    Connect to the resident");
  if(mode==1&&link!=null)GUI.Box(new Rect(12,162,327,88),$"{link.latency} ms    /    Tick {s.tick}    /    F2  Connection");
  if(mode==1&&link!=null)GUI.Label(new Rect(22,185,308,64),link.status);
  GUI.Label(new Rect(17,252,325,55),$"Left {s.left:F1} m    Front {s.front:F1} m    Right {s.right:F1} m\n{(s.grounded?"Grounded":"Airborne")}    H  Toggle overlay");
  GUI.Box(new Rect(Screen.width-218,12,206,86),"VILLAGE    /    "+(sunlight>.33f?"DAY":"NIGHT"));
  GUI.Label(new Rect(Screen.width-204,38,192,65),$"Energy {energy:P0}    Rain {rain:P0}\nLight {sunlight:P0}    Ear {loudest:P0}\nLast applied  {applied}");
  string driver=mode==0?"DEMO":mode==2?"MANUAL":burst>0?"AI ACTING":applied>0&&link!=null&&link.status=="Connected"?"AI LIVE":"AI WAITING";
  GUI.Box(new Rect(12,12,327,145),"WILLOW VALE    /    "+driver+(paused?"    PAUSED":""));
  GUI.Label(new Rect(26,39,305,117),$"{names[stops[s.stage]]}    {s.range:F1} m    {s.bearing:F0}°    |    Delivered {s.deliveries}\n{s.goal}    {(s.grow>0?s.grow.ToString("F1")+" s":"")}\nHolding   {s.item}     Move {a.move:F1}   Turn {a.turn:F1}\n{s.eventText}\n{io}");
  GUI.Box(new Rect(10,Screen.height-56,Screen.width-20,48),"1  Eyes      2  Follow      3  Free      Tab  Driver      P  Pause\n"+(view==3?"IJKL  Fly    U/O  Down/up    Right drag  Look":mode==2?"W/S  Move    A/D  Turn    Space  Jump    E  Use":"Gold diamond marks the next stop"));
 }
}
