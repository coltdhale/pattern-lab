using UnityEngine;
using System;
using System.Collections.Generic;

// The viewer, labels and demonstration are never sensor inputs. The SSH
// protocol contains a separate, explicit set of learner and evaluator fields.
public partial class Village {
    [Serializable] sealed class Wire {
        public int protocol=2,tick,applied,stage,deliveries;
        public string retina,item;
        public float[] ears,flow,sight;
        public float energy,left,front,right,daylight,rain;
        public bool grounded,contact;
    }
    [Serializable] sealed class BodySave {
        public Vector3 position;
        public float yaw,energy=1,clock,grow;
        public int stage,deliveries;
    }
    const string slot="kevBodyV2";
    const int visible=~(1<<30);
    readonly Transform[] landmarks=new Transform[5];
    readonly Transform[] drops=new Transform[48];
    readonly float[] bands=new float[6];
    readonly AudioSource[] sounds=new AudioSource[5];
    readonly Vector3[] emitters=new Vector3[5];
    readonly int[] frequency={0,1,2,2,0};
    Camera eyeCam;
    Light sun;
    RenderTexture retina;
    Texture2D pixels;
    Vector3 prevPos;
    float prevYaw,energy,sunlight,rain,worldTime,saveDue,burst,loudest;
    int applied;
    bool contact;
    Wire cached;

    string Host(){return PlayerPrefs.GetString("kevHost","valyria");}
    void Settings(bool open){
        settings=open;target=Host();Reconnect();
    }
    void SaveBody(){
        if(mode!=1||!hero)return;
        var state=new BodySave{position=hero.position,yaw=hero.eulerAngles.y,
            clock=worldTime,energy=energy,stage=s.stage,deliveries=s.deliveries,
            grow=Mathf.Max(0,ready-worldTime)};
        PlayerPrefs.SetString(slot,JsonUtility.ToJson(state));PlayerPrefs.Save();
        saveDue=Time.unscaledTime+10;
    }
    void SwitchDriver(int choice){
        SaveBody();
        mode=choice;
        var state=new BodySave();
        if(mode==1&&PlayerPrefs.HasKey(slot)){
            state=JsonUtility.FromJson<BodySave>(PlayerPrefs.GetString(slot));
        }
        // A demonstration or keyboard run has its own throwaway world.
        body.enabled=false;
        hero.SetPositionAndRotation(state.position,Quaternion.Euler(0,state.yaw,0));
        body.enabled=true;
        speedY=phase=nextUse=0;home=false;applied=0;
        energy=Mathf.Clamp01(state.energy);worldTime=state.clock;ready=worldTime+state.grow;
        s=new State{stage=Mathf.Clamp(state.stage,0,5),deliveries=state.deliveries,
            eventText=mode==1?"Waiting for the resident":"Local session"};
        plant.localScale=Vector3.one*(s.stage==2?.18f:s.stage==3?1-.8f*state.grow/5:0);
        marker.position=pos[stops[s.stage]]+Vector3.up*4.6f;
        EnvironmentStep();Observe();Reconnect();
    }
    void ResetMotion(){
        burst=nextRead=0;contact=false;cached=null;
        prevPos=hero.position;prevYaw=hero.eulerAngles.y;
        foreach(var source in sounds)source.mute=paused||settings;
    }
    void SetupSenses(){
        foreach(var piece in hero.GetComponentsInChildren<Transform>(true))piece.gameObject.layer=30;
        marker.gameObject.layer=30;
        foreach(var sign in signs)sign.gameObject.layer=30;
        sun=FindObjectOfType<Light>();
        eyeCam=new GameObject("Retina").AddComponent<Camera>();
        eyeCam.enabled=false;eyeCam.aspect=1.25f;eyeCam.fieldOfView=72;
        eyeCam.nearClipPlane=.045f;eyeCam.farClipPlane=36;
        eyeCam.cullingMask=visible;eyeCam.clearFlags=CameraClearFlags.SolidColor;
        retina=new RenderTexture(20,16,16,RenderTextureFormat.ARGB32);
        eyeCam.targetTexture=retina;
        pixels=new Texture2D(20,16,TextureFormat.RGB24,false);
        landmarks[4]=Box("Wagon",new Vector3(0,1,11),new Vector3(2,2,1),new Color(.32f,.27f,.65f),true);
        for(int i=0;i<drops.Length;i++){
            drops[i]=Box("Rain",Vector3.zero,new Vector3(.018f,.28f,.018f),new Color(.67f,.79f,.91f));
        }
        RenderSettings.fog=true;RenderSettings.fogMode=FogMode.ExponentialSquared;
        SetupSound();
    }
    void ReleaseSenses(){
        if(eyeCam){eyeCam.targetTexture=null;Destroy(eyeCam.gameObject);}
        if(retina){retina.Release();Destroy(retina);}
        if(pixels)Destroy(pixels);
        foreach(var source in sounds)if(source)Destroy(source.clip);
    }
    void EnvironmentStep(){
        // Six simulated minutes per day. Atmosphere, crops and sound share
        // the same simulation time, including while the resident is thinking.
        float theta=worldTime*(2*Mathf.PI/360);
        sunlight=Mathf.SmoothStep(0,1,Mathf.InverseLerp(-.25f,.75f,Mathf.Cos(theta)));
        rain=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.48f,.94f,Mathf.Sin(worldTime*.042f-.9f)));
        sun.transform.rotation=Quaternion.Euler(85*Mathf.Cos(theta),theta*Mathf.Rad2Deg-35,0);
        sun.intensity=(.06f+sunlight*.99f)*(1-.48f*rain);
        sun.color=Color.Lerp(new Color(1,.56f,.3f),Color.white,sunlight);
        RenderSettings.ambientLight=Color.Lerp(new Color(.11f,.15f,.31f),Color.white*.7f,sunlight);
        var sky=Color.Lerp(new Color(.023f,.04f,.12f),new Color(.55f,.78f,.96f),sunlight);
        sky=Color.Lerp(sky,sky.grayscale*Color.white,rain*.74f);
        RenderSettings.fogDensity=.009f+.045f*rain;
        RenderSettings.fogColor=cam.backgroundColor=eyeCam.backgroundColor=sky;
        for(int i=0;i<drops.Length;i++){
            var drop=drops[i];drop.gameObject.SetActive(i<rain*drops.Length);
            if(drop.gameObject.activeSelf)drop.position=hero.position+new Vector3(
                Mathf.Repeat(i*2.83f,9)-4.5f,Mathf.Repeat(i*1.37f-9*worldTime,6),
                Mathf.Repeat(i*5.6f,10)-5);
        }
        var wagon=new Vector3(10*Mathf.Sin(worldTime*.13f),1,11);
        if(Mathf.Abs(hero.position.z-11)>1.05f||Mathf.Abs(hero.position.x-wagon.x)>1.55f)
            landmarks[4].position=wagon;
        Physics.SyncTransforms();
        Mix();
    }
    void Exert(CollisionFlags flags,bool jumped,float dt){
        contact|=(flags&CollisionFlags.Sides)!=0;
        float effort=Mathf.Abs(a.move)+.25f*Mathf.Abs(a.turn);
        energy=Mathf.Clamp01(energy+dt*(effort<.01f?.045f:-.012f*effort*(1+rain*.45f))
                             -(jumped?.025f:0)-(a.use?.002f:0));
    }

    // Non-musical, filtered noise. Water, insects, wind, rain and footfall
    // share the same attenuation, pan and obstruction in both ears and audio.
    void SetupSound(){
        var rng=new System.Random(43);
        for(int i=0;i<sounds.Length;i++){
            var clip=AudioClip.Create("Ambient "+i,22050,1,22050,false);
            var data=new float[22050];float smooth=0,low=0;
            for(int k=0;k<data.Length;k++){
                float x=(float)rng.NextDouble()*2-1;
                smooth+=.22f*(x-smooth);low+=.035f*(x-low);
                data[k]=frequency[i]==0?low:frequency[i]==1?smooth-low:(x-smooth)*.25f;
            }
            clip.SetData(data,0);
            var source=sounds[i]=gameObject.AddComponent<AudioSource>();
            source.loop=true;source.spatialBlend=0;source.clip=clip;source.volume=0;source.Play();
        }
    }
    void Mix(){
        emitters[0]=landmarks[4].position;emitters[1]=new Vector3(6,.6f,7);
        emitters[2]=new Vector3(-12,1,-14);
        var ear=hero.position+Vector3.up*1.5f;
        emitters[3]=ear;emitters[4]=hero.position;
        Array.Clear(bands,0,6);loudest=0;
        for(int i=0;i<5;i++){
            var delta=emitters[i]-ear;
            float pan=Vector3.Dot(hero.right,delta.normalized);
            float level=i==0?.6f:i==1?.45f:i==2?.12f+.5f*(1-sunlight):
                i==3?.35f*rain:body.isGrounded?Mathf.Abs(a.move)*Mathf.Pow(Mathf.Sin(phase),8)*.5f:0;
            level/=1+.035f*delta.sqrMagnitude;
            if(delta.magnitude>.2f&&Physics.Raycast(ear,delta.normalized,delta.magnitude-.15f,visible))level*=.26f;
            sounds[i].panStereo=pan;sounds[i].volume=level;
            for(int side=0;side<2;side++){
                int b=frequency[i]+3*side;
                bands[b]=Mathf.Clamp01(bands[b]+level*Mathf.Sqrt(.5f*(1+(side==0?-1:1)*Mathf.Clamp(pan,-1,1))));
                loudest=Mathf.Max(loudest,bands[b]);
            }
        }
    }
    string Frame(){
        if(cached==null){
            var eye=hero.position+Vector3.up*1.6f;
            eyeCam.transform.SetPositionAndRotation(eye,hero.rotation*Quaternion.Euler(9,0,0));
            var previous=RenderTexture.active;
            try{
                eyeCam.Render();RenderTexture.active=retina;
                pixels.ReadPixels(new Rect(0,0,20,16),0,0,false);
                pixels.Apply(false);
            }finally{RenderTexture.active=previous;}
            // Local reflectance and depth only, with per-sample occlusion.
            var sight=new List<float>();
            foreach(var obj in landmarks){
                var p=eyeCam.WorldToViewportPoint(obj.position);
                if(p.z<=0||p.x<0||p.x>1||p.y<0||p.y>1)continue;
                RaycastHit hit;
                if(!Physics.Raycast(eye,obj.position-eye,out hit,30,visible)||hit.transform!=obj)continue;
                float h,sat,v;
                Color.RGBToHSV(obj.GetComponent<Renderer>().material.color,out h,out sat,out v);
                if(v*(.14f+sunlight)*Mathf.Exp(-hit.distance*RenderSettings.fogDensity)<.047f)continue;
                var rel=hero.InverseTransformPoint(hit.point)/30;
                sight.Add(h);sight.Add(rel.x);sight.Add(rel.z);
            }
            var d=Quaternion.Euler(0,-prevYaw,0)*(hero.position-prevPos);
            var flow=new[]{Mathf.Clamp(d.x/4,-1,1),Mathf.Clamp(d.z/4,-1,1),
                           Mathf.DeltaAngle(prevYaw,hero.eulerAngles.y)/180};
            prevPos=hero.position;prevYaw=hero.eulerAngles.y;
            cached=new Wire{applied=applied,retina=Convert.ToBase64String(pixels.GetRawTextureData()),
                ears=bands,flow=flow,sight=sight.ToArray(),grounded=body.isGrounded,contact=contact,
                energy=energy,left=s.left,front=s.front,right=s.right,daylight=sunlight,rain=rain,
                stage=s.stage,item=s.item,deliveries=s.deliveries};
            contact=false;
        }
        cached.tick=s.tick;
        return JsonUtility.ToJson(cached);
    }
}
