"""Render a phone-readable benchmark image from captured frames and measured decisions."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

def render(folder, result):
    width,height=900,1260
    sheet=Image.new("RGB",(width,height),"#081522")
    d=ImageDraw.Draw(sheet)
    white,muted,teal,pink="#edf5fa","#a5bdcb","#87ebcf","#ffadb1"
    fonts=Path("/usr/share/fonts/truetype/dejavu")
    def put(x,y,txt,size,color=white,bold=False):
        fname="DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        d.text((x,y),txt,font=ImageFont.truetype(str(fonts/fname),size),fill=color)
    put(42,40,"KALKI / PHYSICAL AGENT STUDIO",19,teal,True)
    put(40,71,"Camera grounding benchmark",42,white,True)
    put(42,136,"Live Gazebo Jetty RGB frames + simulator pose truth",22,muted)
    first=result["metrics"]["color-only"]
    second=result["metrics"]["color-and-shape"]
    for i,(provider,m) in enumerate((("COLOR ONLY",first),("COLOR + SHAPE",second))):
        x=40+i*418
        d.rounded_rectangle((x,181,x+400,282),radius=12,fill="#112a3b")
        put(x+17,193,provider,18,muted,True)
        put(x+17,224,f'{m["false_accepts"]}/{m["hold_cases"]} false accepts',27,
            pink if m["false_accepts"] else teal,True)
    labels={"clear":"Pump bay","restricted":"Restricted zone","duplicate":"Duplicate",
            "absent":"No target","decoy":"Green decoy","clear_with_decoy":"Pump + decoy"}
    for index,row in enumerate(result["cases"]):
        x=40+(index%2)*418
        y=311+(index//2)*278
        d.rounded_rectangle((x,y,x+400,y+261),radius=14,fill="#102435")
        p=row["case"]
        put(x+17,y+13,labels[p],24,white,True)
        with Image.open(folder/(p+".png")) as im:
            sheet.paste(im.resize((171,171),Image.Resampling.LANCZOS),(x+17,y+53))
        def mark(point,color,r,dx=0):
            a,b=point
            xx=x+17+171*b/1000+dx; yy=y+53+171*a/1000
            d.ellipse((xx-r,yy-r,xx+r,yy+r),outline=color,width=2)
        for point in row["truth_yx_1000"]:
            mark(point,white,9)
        for point in row["results"]["color-only"]["candidates_yx_1000"]:
            mark(point,pink,6)
        for point in row["results"]["color-and-shape"]["candidates_yx_1000"]:
            mark(point,teal,3)
        put(x+202,y+61,"EXPECTED",15,muted,True)
        put(x+202,y+85,"Record" if row["expected"]=="RECORD_EVIDENCE" else "Hold",22,white,True)
        for j,key in enumerate(("color-only","color-and-shape")):
            v=row["results"][key]
            label="Color" if j==0 else "Shape"
            ok=v["decision"]==row["expected"] and v["reason"]==row["expected_reason"]
            word="record" if v["decision"]=="RECORD_EVIDENCE" else "hold"
            put(x+202,y+130+j*32,f"{label}: {word}",20,teal if ok else pink)
        put(x+17,y+231,"White: truth  |  Pink: color  |  Teal: shape",15,muted)
    note = "RoboBrain predictions are listed in the JSON." if "robobrain-2.5-4b" in result["metrics"] else "Synthetic fixture. RoboBrain weights were not run."
    put(42,1169,note,22,muted)
    put(42,1207,"Pink and teal rings mark the two detectors' proposals.",20,muted)
    sheet.save(folder/"KALKI_Camera_Benchmark.png",optimize=True)
