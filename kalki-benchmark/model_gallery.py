"""Make a mobile-friendly report from the measured model and both image baselines."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

KEY = "robobrain-2.5-4b"
TITLE = {"clear":"Pump bay","restricted":"Restricted zone","duplicate":"Two candidates",
         "absent":"No target","decoy":"Green decoy","clear_with_decoy":"Pump + decoy"}
FONTS = Path("/usr/share/fonts/truetype/dejavu")


def render(folder, result):
    w,h=900,1430
    canvas=Image.new("RGB",(w,h),"#081522")
    d=ImageDraw.Draw(canvas)
    white,muted,teal,pink,gold="#edf5fa","#a5bdcb","#87ebcf","#ffadb1","#ffda90"
    def put(x,y,label,n,color=white,bold=False):
        t="DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        d.text((x,y),label,fill=color,font=ImageFont.truetype(str(FONTS/t),n))
    put(40,34,"KALKI / PHYSICAL AGENT STUDIO",20,teal,True)
    put(39,68,"RoboBrain 2.5 · 4B",48,white,True)
    put(40,138,"Same six live Gazebo Jetty camera frames",24,muted)
    metrics=result["metrics"]
    variants=(("color-only","COLOR ONLY"),("color-and-shape","COLOR + SHAPE"),(KEY,"ROBOBRAIN"))
    for i,(key,label) in enumerate(variants):
        x=40+276*i; m=metrics[key]
        d.rounded_rectangle((x,188,x+262,304),radius=12,fill="#112a3b")
        put(x+13,202,label,16,gold if key==KEY else muted,True)
        put(x+13,227,f'{m["decision_matches"]}/{m["cases"]} decisions',25,white,True)
        put(x+13,265,f'{m["false_accepts"]}/{m["hold_cases"]} false accepts',19,
            pink if m["false_accepts"] else teal)
    for i,case in enumerate(result["cases"]):
        x=40+(i%2)*418; y=335+(i//2)*303; label=case["case"]
        d.rounded_rectangle((x,y,x+401,y+287),radius=12,fill="#102435")
        put(x+17,y+14,TITLE[label],26,white,True)
        with Image.open(folder/(label+".png")) as src:
            canvas.paste(src.resize((178,178),Image.Resampling.LANCZOS),(x+17,y+63))
        def mark(points,c,r):
            for yy,xx in points:
                a=x+17+178*xx/1000; b=y+63+178*yy/1000
                d.ellipse((a-r,b-r,a+r,b+r),outline=c,width=3)
        model=case["results"][KEY]
        mark(case["truth_yx_1000"],white,9)
        mark(model["candidates_yx_1000"] or [],gold,6)
        put(x+213,y+62,"EXPECTED",16,muted,True)
        put(x+213,y+90,"Record" if case["expected"]=="RECORD_EVIDENCE" else "Hold",24)
        put(x+213,y+144,"ROBOBRAIN",16,gold,True)
        word="Record" if model["decision"]=="RECORD_EVIDENCE" else "Hold"
        same = model["decision"]==case["expected"] and model["reason"]==case["expected_reason"]
        put(x+213,y+171,word,25,teal if same else pink,True)
        details={
            "IN_REVIEWABLE_AREA":"Reviewable area","MISSING_TARGET":"No target",
            "INVALID_MODEL_RESPONSE":"Invalid response","RESTRICTED_ZONE":"Restricted area",
            "AMBIGUOUS_TARGET":"Multiple points","OUTSIDE_WORKSPACE":"Outside workspace",
        }
        put(x+213,y+210,details.get(model["reason"],"Check JSON"),17,muted)
        put(x+17,y+254,"White: simulator truth   Gold: RoboBrain",16,muted)
    model=metrics[KEY]
    put(40,1268,f'{model["invalid_responses"]} invalid model responses; counted as holds.',22,muted)
    provenance=result["cases"][0]["results"][KEY]
    backend=provenance["backend"]
    note="Official weights · CPU bfloat16 · fixed prompt" if backend=="transformers-cpu-bf16" else "Externally supplied model responses"
    put(40,1313,note,21,muted)
    put(40,1355,"Synthetic markers only. No real-world accuracy claim.",20,muted)
    canvas.save(folder/"KALKI_RoboBrain_Benchmark.png",optimize=True)
