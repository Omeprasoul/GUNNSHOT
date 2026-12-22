"""Generate AYO-only eligibility from the user's bank taxonomy, not ASR."""
import json,re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
index=json.loads((root/'bank/index.json').read_text())
flags=[bool(re.fullmatch(r'ayo(?:\s+soft|(?:\s+ayo)+)?',r['label'].strip(),re.I)) for r in index]
assert len(flags)==79 and sum(flags)==29
assert all(not r['yo_offset_frames'] or f for r,f in zip(index,flags))
(root/'src/ayo_mode_index.h').write_text('/* Generated from bank/index.json; pure AYO, AYO SOFT, repeated AYO only. */\nstatic const uint8_t ayo_only[BANK_COUNT]={'+','.join(str(int(f)) for f in flags)+'};\n')
