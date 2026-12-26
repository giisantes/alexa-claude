"""Offline wake check using a caller-supplied recording. No hardware, cloud or commands."""
import argparse
import wave
from satellite.continuous import Room,NAMES,spotter,detect,transcribe
from satellite.build import MODELS
from stock.desk import NAME


def chunks(recording):
    if (recording.getframerate(),recording.getsampwidth(),recording.getnchannels())!=(16000,2,1):
        raise ValueError("Use 16 kHz, 16-bit mono PCM WAV")
    if recording.getnframes()>16000*25:
        raise ValueError("Use a clip no longer than 25 seconds")
    while block:=recording.readframes(1280):
        yield "audio-chunk",{"rate":16000,"channels":1,"width":2},block
    yield "audio-stop",{},b""


def check(recording,factory,model,names,spot=None):
    room=Room(model,10430,factory,lambda:names,spot=spot)
    audio=chunks(recording)
    try:
        if not detect(room,audio):
            return None
        return transcribe(room,audio)
    finally:
        room.reset()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model",required=True,help="Extracted English Vosk model folder")
    parser.add_argument("--dot",choices=MODELS,required=True)
    parser.add_argument("--alias",action="append",default=[])
    parser.add_argument("wav")
    args=parser.parse_args()
    if any(not NAME.fullmatch(n) for n in args.alias):
        parser.error("Aliases must be 3–18 lowercase letters")
    from vosk import KaldiRecognizer,Model,SetLogLevel
    SetLogLevel(-1)
    model=Model(args.model)
    with wave.open(args.wav,"rb") as source:
        result=check(source,lambda:KaldiRecognizer(model,16000),args.dot,(*NAMES,*args.alias),
                     spotter(KaldiRecognizer,model))
    if result is None:
        raise SystemExit("No wake detected.")
    if not result:
        raise SystemExit("Wake detected but no usable command followed.")
    print("Would route:",result)


if __name__=="__main__":
    main()
