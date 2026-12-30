import asyncio, os, subprocess, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import edge_tts

OUT = Path("dist")
OUT.mkdir(exist_ok=True)
W, H = 1280, 720
VOICE = "en-GB-SoniaNeural"
SCENES = [
("DON'T GET LEFT BEHIND", "AI can be useful. You do not need to be technical to get started.", "Welcome. Today, we'll look at seven simple ways ChatGPT can help with everyday tasks. You only need to start with a question."),
("1. EXPLAIN SOMETHING", "Make complicated information easier to understand.", "If a letter or article feels complicated, ask ChatGPT to explain it in simple everyday English. Use non-private text, and check important details against the original."),
("2. DRAFT AN EMAIL", "Get a polite first draft in seconds.", "Ask it to write a polite email to reschedule an appointment. Tell it the tone and length you want, then replace placeholders and check every detail before sending."),
("3. SUMMARISE A LONG TEXT", "Find the main points, dates and actions.", "Paste a non-private text and ask for five bullet points. You can also ask it to list dates and actions you should verify. Always check important details in the original."),
("4. PLAN A TRIP", "Organise ideas by day and neighbourhood.", "ChatGPT can help organise a relaxed itinerary and packing list. Opening hours, transport, prices and entry rules change, so verify them with official sources before booking."),
("5. ORGANISE YOUR WEEK", "Turn a messy task list into a realistic plan.", "List your tasks and ask for a realistic weekly plan with breaks. If the result feels too full, ask it to simplify the schedule. You remain in control."),
("6. LEARN SOMETHING NEW", "Ask for one small lesson at a time.", "Use ChatGPT as a patient learning partner. Ask for a beginner lesson, an example and a practice question. If the explanation is too technical, ask for simpler words."),
("7. TRANSLATE AND PRACTISE", "Learn phrases and practise a conversation.", "Ask for a translation and a sample conversation. For official documents, use a qualified translator or the relevant authority rather than relying on AI alone."),
("A BETTER PROMPT", "TASK + CONTEXT + FORMAT", "Tell ChatGPT what you want it to do, the context it needs and how you want the answer. Clear instructions usually make the conversation more useful."),
("YOUR TURN", "Which of these seven would help you most?", "Tell us in the comments. Subscribe to Don't Get Left Behind for calm, practical lessons that make technology easier to use. AI can make mistakes, so check important answers and never share passwords or private identification details.")
]

def font(size, bold=False):
    candidates = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for p in candidates:
        if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default()

async def make_audio(text, path):
    await edge_tts.Communicate(text, VOICE, rate="-5%").save(str(path))

def wrap(draw, text, fnt, max_width):
    words, lines, line = text.split(), [], ""
    for word in words:
        test = (line + " " + word).strip()
        if draw.textbbox((0,0), test, font=fnt)[2] <= max_width: line = test
        else:
            if line: lines.append(line)
            line = word
    if line: lines.append(line)
    return lines

def make_slide(title, subtitle, idx, path):
    img = Image.new("RGB", (W,H), (8,17,35))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((64,58,1216,662), radius=30, fill=(15,31,57), outline=(43,75,112), width=3)
    d.text((105,96), "DON'T GET LEFT BEHIND  /  AI FOR EVERYDAY PEOPLE", font=font(22,True), fill=(125,190,255))
    d.rounded_rectangle((105,170,235,180), radius=5, fill=(69,150,255))
    ftitle, fsub = font(58,True), font(34)
    lines = wrap(d, title, ftitle, 1040)
    y = 235
    for line in lines:
        d.text((105,y), line, font=ftitle, fill=(247,249,252)); y += 78
    y += 30
    for line in wrap(d, subtitle, fsub, 1040):
        d.text((108,y), line, font=fsub, fill=(190,207,229)); y += 52
    d.text((108,600), f"EPISODE 001  •  {idx:02d}/{len(SCENES):02d}", font=font(18,True), fill=(125,150,180))
    img.save(path)

async def main():
    clips=[]
    for i,(title,sub,narration) in enumerate(SCENES,1):
        png, mp3, mp4 = OUT/f"scene-{i:02d}.png", OUT/f"scene-{i:02d}.mp3", OUT/f"scene-{i:02d}.mp4"
        make_slide(title,sub,i,png)
        await make_audio(narration,mp3)
        subprocess.run(["ffmpeg","-y","-loop","1","-i",str(png),"-i",str(mp3),"-c:v","libx264","-tune","stillimage","-c:a","aac","-b:a","160k","-pix_fmt","yuv420p","-shortest","-vf","scale=1280:720","-r","25",str(mp4)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        clips.append(mp4)
    listing=OUT/"concat.txt"
    listing.write_text("\n".join(f"file '{p.resolve()}'" for p in clips)+"\n")
    final=OUT/"dglb-episode-001-draft.mp4"
    subprocess.run(["ffmpeg","-y","-f","concat","-safe","0","-i",str(listing),"-c","copy","-movflags","+faststart",str(final)],check=True)
    print(f"Rendered {final} ({final.stat().st_size} bytes)")

if __name__ == "__main__":
    asyncio.run(main())
