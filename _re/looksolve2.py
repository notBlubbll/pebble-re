"""Find bit layouts where ALL observed look values decode to small fields."""
import sys

NAMES = "eye_shape ear_size nose_size eye_color hair_color skin_color hair_type shirt_color boot_color brows mouth beard".split()
OTHERS = [657942, 4194837, 4309560, 5767384, 6003201, 9450710, 10494465, 11552130,
          12165650, 16875520, 16880193, 16880525, 17039552, 17408556, 18883838,
          19243088, 19539657, 19801153, 20321360, 20851861, 21770900, 22806736,
          22872578, 22943034, 23675410, 25002624, 26214412, 26551218, 27657352,
          27925762, 28838920, 34117998, 34473986, 36012766, 37589506, 37919293,
          38310426, 38634608, 39433020, 39452864, 39458432, 39953737, 54409756,
          56792192, 73544728, 76644738, 85034202, 85111316, 85830184, 88211972,
          89596713, 89661954, 93863850, 95034662, 95697804, 103891162,
          105260853, 106043160, 106246017, 117537022, 119182362, 122340286,
          136911698, 158695304, 160661734, 169876012, 178787396, 203005309,
          203827645, 205587541, 218202112, 218211542, 218212160, 220480024,
          221287454, 223159500, 223616409, 223724446, 223883176, 223884289,
          226894233, 229501605, 229639360, 230028200, 230111545, 235674736,
          243967645, 244990688, 247276346, 277493993, 277493994, 287840104,
          289072448, 293607680, 304007218, 306582824, 321707333, 547498514,
          558437056, 559552862, 570438728, 691078184, 755220808, 1093015424,
          1093730920, 1109199469, 1313408408, 1648366120, 1715901754,
          1900101862, 2156566542, 2186687804, 2187035678, 2192603581,
          2220105217, 2253112089, 2270832698, 2302772454, 2377791770,
          2770503460, 3242136126, 3243586837, 3255312704, 3260975968,
          3347810940, 3391512509]
TARGET = 243970132
TVALS = [1, 2, 2, 3, 4, 3, 4, 2, 4, 0, 4, 0]
MAXW = 8
MAXVAL = int(sys.argv[1]) if len(sys.argv) > 1 else 4
USE_TARGET = len(sys.argv) > 2 and sys.argv[2] == 'target'

sols = []


def dfs(i, pos, widths, order):
    if i == len(NAMES):
        sols.append((order, tuple(widths), pos))
        return
    for w in range(1, MAXW + 1):
        if order == "lsb":
            if pos + w > 32:
                continue
            pos2 = pos + w
            mask = (1 << w) - 1
            vals = [(o >> pos) & mask for o in OTHERS]
        else:
            if pos - w < 0:
                continue
            pos2 = pos - w
            mask = (1 << w) - 1
            vals = [(o >> (pos - w)) & mask for o in OTHERS]
        if any(v > MAXVAL for v in vals):
            continue
        if USE_TARGET:
            if order == "lsb":
                tv = (TARGET >> pos) & mask
            else:
                tv = (TARGET >> (pos - w)) & mask
            if tv != TVALS[i]:
                continue
        widths.append(w)
        dfs(i + 1, pos2, widths, order)
        widths.pop()


for order in ("lsb", "msb"):
    dfs(0, 0 if order == "lsb" else 32, [], order)

print("maxval", MAXVAL, "target", USE_TARGET, "solutions:", len(sols))
for s in sols[:200]:
    order, widths, end = s
    print(order, widths, "sum", sum(widths), "end", end)
