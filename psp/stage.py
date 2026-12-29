"""Stage a personal PSP copy without writing to the original game."""
from pathlib import Path
import argparse, configparser, shutil
from verify import inspect, check_levels

parser = argparse.ArgumentParser()
parser.add_argument("game", type=Path, help="Steam POSTAL1 directory")
parser.add_argument("destination", type=Path, help="New, empty PSP/GAME/POSTAL directory")
args = parser.parse_args()
src = args.game.resolve(strict=True)
dst = args.destination.resolve()
pbp = Path(__file__).resolve().parents[1]/"EBOOT.PBP"
if src == dst or src in dst.parents or dst in src.parents:
    parser.error("Destination must be separate from the source")
if dst.exists() and (not dst.is_dir() or any(dst.iterdir())):
    parser.error("Destination must be empty to protect existing saves and settings")
required = ("POSTAL.INI", "res/res.sak", "res/game/game.sak", "res/shell/shell.sak",
            "res/game/22050_16.sak", "res/levels/postal plus realms.ini",
            "res/cutscene/abstract.bmp", "title/logo2.bmp")
for path in (pbp, *(src/file for file in required)):
    if not path.is_file():
        parser.error(f"Missing {path}")
try:
    inspect(pbp)
    check_levels(src)
except (KeyError, ValueError, OSError, configparser.Error) as error:
    parser.error(f"Invalid package or game data: {error}")
ini = configparser.ConfigParser(interpolation=None, strict=False)
ini.optionxform = str
ini.read(src/"POSTAL.INI",encoding="latin1")
for section in ("Video", "Input", "Audio", "Keys"):
    if not ini.has_section(section):
        parser.error(f"Missing [{section}] in POSTAL.INI")
ini["Paths"] = dict.fromkeys(("CD","HD","VD","Sound","Game","Hoods"),".")
ini["Video"].update(UseCurrentDeviceDimensions="0",DeviceWidth="848",DeviceHeight="480")
ini["Input"].update(UseMouse="0",UseNewMouse="0",UseJoystick="0")
ini["Audio"].update(DeviceRate="22050",DeviceBits="16")
ini["Keys"].update(Up="W",Down="S",MoveLeft="A",MoveRight="D",FireLeft="Left",
                   FireRight="Right",FireUp="Up",FireDown="Down",PrevWeapon="Left Bracket",
                   NextWeapon="Right Bracket",Rejuvenate="Space",Execute="X",NextLevel="F1",
                   Fire="Control",Duck="F",Run1="Shift")
dst.mkdir(parents=True,exist_ok=True)
for folder in ("res","title"):
    shutil.copytree(src/folder,dst/folder,ignore=shutil.ignore_patterns("savegame"),copy_function=shutil.copyfile)
(dst/"savegame").mkdir(exist_ok=True)
with (dst/"POSTAL.INI").open("w",encoding="latin1",newline="\n") as f:
    ini.write(f)
shutil.copyfile(pbp,dst/pbp.name)
print(dst)
