"""Founding of ClaudeTown.

This module holds the authored seed of the world — the town of Saltreach, its
physical and civic systems, and its first six residents — and writes it out as
JSON state plus the day-000 founding story. It is run exactly once, on cold
start, by run.py. After that the town exists and daily runs take over.

The seed is deliberately hand-written: a believable little society needs a
backstory with real fault lines (water, debt, an old wrong) for interesting
choices to grow from later.
"""

from __future__ import annotations

from . import world
from .memory import MemoryStream

# --------------------------------------------------------------------------
# The town: a dry valley at the head of a failing creek.
# --------------------------------------------------------------------------

TOWN = {
    "name": "Saltreach",
    "day": 0,
    "season": "late spring",
    "calendar": "Year 3 of the settlement, the first warm days before summer",
    "summary": (
        "A village of a few dozen souls at the head of Salt Creek, built around "
        "a single deep well. The creek runs fresh in spring and turns low and "
        "brackish by high summer, so the well is the town's life — and whoever "
        "holds the well holds the town."
    ),
    "locations": [
        {"id": "mother_well", "name": "The Mother Well",
         "desc": "A stone-collared deep well at the town's centre, the only "
                 "reliable fresh water. Drawn on a ration and kept under lock by "
                 "the Well-Keeper."},
        {"id": "salt_creek", "name": "Salt Creek",
         "desc": "The seasonal creek that gives the town its name. Fresh now, "
                 "but it drops and turns brackish as summer comes. Used for "
                 "washing and what little irrigation the rations allow."},
        {"id": "council_hall", "name": "The Commons",
         "desc": "A long timber hall that doubles as meeting place and council "
                 "room. The town's decisions are argued out here."},
        {"id": "brans_store", "name": "Bran's Store",
         "desc": "The only shop: grain, salt, tools, thread, and gossip. Silas "
                 "Bran keeps the ledger — and his thumb on the scale."},
        {"id": "calder_fields", "name": "Calder Fields",
         "desc": "Ruth Calder's barley and bean plots on the south slope, the "
                 "largest planting in Saltreach and the thirstiest."},
        {"id": "infirmary", "name": "Mara's Cottage",
         "desc": "Mara Quill's cottage and the nearest thing to an infirmary, "
                 "hung with dried herbs. People come here to be mended and to "
                 "remember."},
        {"id": "midden_ditch", "name": "The Midden Ditch",
         "desc": "The drainage cut below the houses where waste runs off toward "
                 "the lower creek. Nobody likes to think about it; everyone "
                 "lives downstream of someone."},
    ],
    "systems": {
        "water": {
            "well_level": 78,            # percent full of the cistern below the well
            "daily_recharge": 4,         # percent per day from the aquifer
            "ration_liters": 12,         # per person per day, set by the council
            "creek_state": "fresh",      # fresh -> low -> brackish as summer deepens
            "notes": "Rationing is enforced by the Well-Keeper. Overdraws are the "
                     "town's sharpest quarrel.",
        },
        "food": {
            "grain_store": 60,           # days of communal reserve
            "harvest_outlook": "uncertain — depends on whether the fields get water",
            "store_stock": 70,           # percent of normal goods on Bran's shelves
        },
        "housing": {
            "dwellings": 9,
            "occupied": 8,
            "condition": "mostly sound; two roofs need a carpenter's hand",
        },
        "sewage": {
            "midden_state": "manageable",
            "contamination_risk": "low for now, rising as the creek drops",
            "notes": "If waste fouls the lower creek in summer, sickness follows.",
        },
        "work": {
            "town_fund": 240,            # coin in the communal treasury
            "roles": {
                "steward": "Eda Marsh",
                "well_keeper": "Tomas Vey",
                "storekeeper": "Silas Bran",
                "healer": "Mara Quill",
            },
        },
        "politics": {
            "structure": "An elected Steward (Eda Marsh) leads a council of three "
                         "that meets in the Commons. Big decisions — rationing, the "
                         "fund, disputes — are meant to be put to the council.",
            "council": ["Eda Marsh", "Mara Quill", "Silas Bran"],
            "open_questions": [
                "Should Ruth Calder be allowed to cut a second channel to water "
                "the fields, when it may drop the well?",
                "What is owed, if anything, to the herders who used the spring "
                "before the founders came?",
            ],
        },
    },
    "tensions": [
        "Ruth wants water for the fields; Eda and Tomas want it hoarded for the "
        "summer. The well cannot serve both.",
        "Silas owes the town fund and quietly marks up his prices to claw out of "
        "debt; people are starting to notice.",
        "Jonah, the newcomer, distrusts the council and the council distrusts him.",
        "Only Mara — and Eda — remember exactly how the founders took the spring.",
    ],
    "events": [],   # rolling town-level log, appended to each day
}


# --------------------------------------------------------------------------
# The cast. Needs are 0-100 where 100 is good (well-fed, rested, content).
# Relationship affinity runs -100 (enmity) to 100 (devotion).
# --------------------------------------------------------------------------

def _needs(hunger=80, rest=80, health=80, water=80, money=50, morale=70):
    return {"hunger": hunger, "rest": rest, "health": health,
            "water": water, "money": money, "morale": morale}


CHARACTERS = [
    {
        "name": "Eda Marsh",
        "age": 58,
        "role": "Steward (founder, elected leader)",
        "personality": (
            "Pragmatic and tireless, with the steel of someone who has buried "
            "people and kept walking. She founded Saltreach and runs it like a "
            "household ledger: order, survival, no waste. She loves this town more "
            "than she'll say, which makes her controlling. She carries a private "
            "guilt about how the founders took the spring, and buries it under work."
        ),
        "traits": ["controlling", "dutiful", "guarded", "long-sighted"],
        "home": "Marsh house",
        "workplace": "council_hall",
        "needs": _needs(money=70, morale=60),
        "goals": [
            "Keep the well above half through the summer.",
            "Hold the council together and keep Ruth's channel from being dug.",
            "Never let the town learn what she'd rather forget about the spring.",
        ],
        "relationships": {
            "Mara Quill": {"affinity": 70, "note": "Oldest friend; the only one who knows what she knows. Lately a sore comfort."},
            "Tomas Vey": {"affinity": 55, "note": "Her enforcer at the well; she leans on him, perhaps too hard."},
            "Ruth Calder": {"affinity": 20, "note": "Admires her drive, fears her appetite for water."},
            "Silas Bran": {"affinity": 10, "note": "Needs his store, distrusts his ledger."},
            "Jonah Reyes": {"affinity": -15, "note": "A stranger who asks too many questions."},
        },
        "memories": [
            ("Three years ago I led twelve families out of Bellhaven and up the dry valley to the spring. We had nothing but mules and grievance.", 9),
            ("The herders were at the spring before us. I told myself the bargain was fair. It was not. Mara was there. We have never spoken of it since.", 10),
            ("Last summer the well dropped to a third and old Pell died of the bad water. I swore that would not happen again on my watch.", 9),
            ("Ruth came to the Commons with a drawing of a second channel from the creek. I said no. She has not let it go.", 6),
            ("I am tired in a way sleep does not touch.", 5),
        ],
    },
    {
        "name": "Tomas Vey",
        "age": 41,
        "role": "Well-Keeper",
        "personality": (
            "Anxious, precise, and rule-bound — he measures the water to the cup "
            "and lies awake over the well-level. He holds the only key to the well "
            "cap and so he is the man everyone argues with, which he hates, because "
            "underneath he wants to be liked. Loyal to Eda, but the role is wearing "
            "a groove in him."
        ),
        "traits": ["anxious", "meticulous", "loyal", "conflict-averse"],
        "home": "Vey house",
        "workplace": "mother_well",
        "needs": _needs(rest=60, morale=45),
        "goals": [
            "Hold the ration exactly and keep the well honest.",
            "Be seen as fair, not as the town's jailer.",
            "Not be the one blamed when the water runs short.",
        ],
        "relationships": {
            "Eda Marsh": {"affinity": 60, "note": "His anchor and the source of his orders."},
            "Ruth Calder": {"affinity": -10, "note": "She overdraws and argues; secretly he sympathises with her."},
            "Silas Bran": {"affinity": 25, "note": "Trades gossip with him at the store."},
            "Mara Quill": {"affinity": 45, "note": "She calms him; he brings her water without charging it to her ration."},
            "Jonah Reyes": {"affinity": 5, "note": "Wary, but the newcomer hasn't crossed him yet."},
        },
        "memories": [
            ("Eda gave me the only key to the well cap and called me the most important man in Saltreach. Some honour. Now I am the man everyone hates.", 8),
            ("Ruth drew nine extra liters last week for her seedlings and dared me to stop her. I logged it and said nothing. I am still ashamed of both choices.", 7),
            ("The well-level reads seventy-eight this morning. By high summer it will halve. I do the sums every night and they do not improve.", 7),
            ("I leave Mara an extra measure of water each week and do not write it down. It is the one rule I am glad to break.", 6),
        ],
    },
    {
        "name": "Ruth Calder",
        "age": 34,
        "role": "Farmer (largest planting in Saltreach)",
        "personality": (
            "Big-hearted and hot-tempered, the hardest worker in the valley and "
            "the most impatient. She believes Saltreach will only survive if it "
            "grows enough food to stop depending on Bellhaven's grain — and that "
            "means water for the fields, now, not hoarded for a drought that might "
            "not come. Generous to neighbours, furious at rules she thinks are "
            "cowardly."
        ),
        "traits": ["ambitious", "hot-tempered", "generous", "stubborn"],
        "home": "Calder house",
        "workplace": "calder_fields",
        "needs": _needs(rest=65, money=40, morale=65),
        "goals": [
            "Win the council's leave to cut a second irrigation channel.",
            "Bring in a barley harvest big enough to feed the town through winter.",
            "Stop being treated like a reckless child by Eda and Tomas.",
        ],
        "relationships": {
            "Eda Marsh": {"affinity": 15, "note": "Respects her, resents being ruled by her caution."},
            "Tomas Vey": {"affinity": -5, "note": "Fights him at the well, suspects he secretly agrees with her."},
            "Silas Bran": {"affinity": 0, "note": "Hates his prices; needs his seed."},
            "Mara Quill": {"affinity": 50, "note": "Trusts the old woman's judgement above the council's."},
            "Jonah Reyes": {"affinity": 30, "note": "Likes his hands and his nerve; something more is flickering."},
        },
        "memories": [
            ("My barley came in thin last year because the ration starved the field at the worst week. I will not watch that happen twice.", 8),
            ("I drew extra water for the seedlings and Tomas just logged it. He didn't stop me. I think part of him wanted me to win.", 6),
            ("Eda told the Commons my channel would 'bleed the well dry.' She has never put a spade in that ground. I have.", 7),
            ("Jonah patched my barn roof in an afternoon and wouldn't take coin for it. I have been thinking about that more than the roof.", 5),
        ],
    },
    {
        "name": "Silas Bran",
        "age": 51,
        "role": "Storekeeper (council member)",
        "personality": (
            "Affable, watchful, and always counting. Silas keeps the only store and "
            "the town's gossip flows across his counter. He came out of the founding "
            "owing the town fund for the goods that stocked his shelves, and he has "
            "been quietly marking up prices to dig himself out — a debt he is "
            "desperate no one examines too closely. A survivor, not a villain, but "
            "the line is thin."
        ),
        "traits": ["transactional", "gossipy", "anxious-under-charm", "indebted"],
        "home": "above the store",
        "workplace": "brans_store",
        "needs": _needs(money=35, morale=55),
        "goals": [
            "Clear his debt to the town fund before the council audits the ledger.",
            "Keep the store stocked and indispensable.",
            "Stay on the winning side of every quarrel.",
        ],
        "relationships": {
            "Eda Marsh": {"affinity": 20, "note": "Defers to her; dreads her ever auditing his books."},
            "Mara Quill": {"affinity": 35, "note": "Old fondness; she sees through him and likes him anyway."},
            "Tomas Vey": {"affinity": 25, "note": "His best gossip-partner."},
            "Ruth Calder": {"affinity": 5, "note": "Good customer, bad temper."},
            "Jonah Reyes": {"affinity": 15, "note": "New blood, new coin; sizing him up."},
        },
        "memories": [
            ("The founding stocked my shelves on the town's credit. Forty-one coin still owed. Every season I mean to clear it and every season I don't.", 8),
            ("I've put a half-coin on the grain and a sliver on the salt. Small enough not to notice. People are starting to notice.", 7),
            ("Mara paid for her willow-bark with a story about my mother instead of coin, and I let her, and felt rich for an hour.", 5),
            ("If Eda ever opens my ledger to the council, I am finished here.", 7),
        ],
    },
    {
        "name": "Jonah Reyes",
        "age": 26,
        "role": "Carpenter (newcomer, arrived 11 days ago)",
        "personality": (
            "Quick-handed and quick-smiling, a drifter who has never stayed "
            "anywhere a season. He walked into Saltreach eleven days ago looking "
            "for work and a roof, and he is good — roofs, barns, the broken well "
            "windlass. He distrusts anyone who tells him what he owes them, which "
            "puts him on a collision course with Eda. Wants, without admitting it, "
            "a reason to stay."
        ),
        "traits": ["charming", "rootless", "skilled", "anti-authority"],
        "home": "the empty ninth dwelling (on sufferance)",
        "workplace": "wherever the work is",
        "needs": _needs(money=30, morale=60, rest=70),
        "goals": [
            "Earn enough coin and goodwill to be allowed to stay.",
            "Figure out whether Saltreach is worth staying for.",
            "Win Ruth's regard without spooking himself off down the road again.",
        ],
        "relationships": {
            "Ruth Calder": {"affinity": 35, "note": "The first person here who looked glad he came."},
            "Mara Quill": {"affinity": 40, "note": "She took him in, fed him, asked nothing."},
            "Eda Marsh": {"affinity": -10, "note": "She watches him like he'll steal the well."},
            "Tomas Vey": {"affinity": 5, "note": "Offered to mend the well windlass; got a nervous maybe."},
            "Silas Bran": {"affinity": 10, "note": "Friendly, both keeping score."},
        },
        "memories": [
            ("I came up the dry valley on a rumour of work and found a town holding its breath over a well.", 6),
            ("Mara fed me the night I arrived and asked nothing. First time in a year someone did that.", 7),
            ("Eda asked me three times where I'd come from and didn't believe any of the answers.", 5),
            ("I fixed Ruth's barn roof for nothing and she looked at me like I'd surprised her. I've been chasing that look since.", 6),
        ],
    },
    {
        "name": "Mara Quill",
        "age": 67,
        "role": "Healer and keeper of the town's memory (council member)",
        "personality": (
            "The conscience of Saltreach. A founding elder, healer, and the one who "
            "remembers everything — including what the others would rather forget "
            "about how the spring was taken from the herders. Gentle but unyielding "
            "on matters of right and wrong. A cough has settled in her chest this "
            "spring that her own herbs won't shift, and she knows what that means, "
            "and is trying to set the town's conscience in order before she goes."
        ),
        "traits": ["wise", "principled", "frail", "unflinching"],
        "home": "infirmary",
        "workplace": "infirmary",
        "needs": _needs(hunger=70, rest=55, health=45, morale=65),
        "goals": [
            "See the wrong done to the herders acknowledged before she dies.",
            "Keep the town from tearing itself apart over the water.",
            "Mend who she can while her hands still work.",
        ],
        "relationships": {
            "Eda Marsh": {"affinity": 65, "note": "Beloved old friend and the person she most needs to face the past."},
            "Ruth Calder": {"affinity": 55, "note": "The future of the town, if it has one; speaks plainly to her."},
            "Jonah Reyes": {"affinity": 45, "note": "Took the stray in; sees a good man under the wandering."},
            "Silas Bran": {"affinity": 35, "note": "Knows his secret debt and keeps it, gently."},
            "Tomas Vey": {"affinity": 45, "note": "Soothes the anxious keeper; he brings her unlogged water."},
        },
        "memories": [
            ("I stood beside Eda when we took the spring from the herders. I have carried it for three years. I do not have three more.", 10),
            ("This cough is not willow-bark's to cure. I have heard it in others. I know the sound of my own ending.", 9),
            ("A town that begins with a theft and never names it will rot from the root. I mean to name it while I can.", 8),
            ("Tomas leaves me water he doesn't write down. Such small mercies are how a town stays human.", 6),
        ],
    },
]


FOUNDING_STORY = """# Day 000 — The Founding of Saltreach

*Year 3 of the settlement. The first warm days before summer.*

Three years ago, twelve families walked out of Bellhaven with mules and
grievance and climbed the dry valley until they reached the spring at its head.
There had been a quarrel down in Bellhaven — over the mill, over the tithes, over
who decided things — and Eda Marsh, who could not abide being decided for, led
the ones who would not stay. They followed the trickle of Salt Creek upstream to
where it came cold out of the rock, and there they stopped, and there they built.

They named the place Saltreach, for the creek that turns brackish in the heat,
and they sank their lives into a single deep well — the Mother Well — because the
creek could not be trusted past midsummer. The well is the town. A few dozen
souls, nine dwellings, a long timber Commons, a store, and the south slope where
the barley grows. That is all of it. It is enough to love and not quite enough to
be safe.

What the histories of Saltreach do not say — what only two people in the town
remember plainly — is that the spring was not empty when the founders came. A
small band of herders had watered their flocks there for years. Eda made a
bargain with them that she has called fair ever since and believed for not one
day of it. The herders went on, downstream, with too little. Mara Quill stood at
Eda's shoulder while it was done, and has carried the weight of it for three
years, and this spring a cough has come into her chest that tells her she will
not carry it for three more.

So this is the town as the first true day dawns over it:

**Eda Marsh**, 58, the Steward, who founded Saltreach and rules it like a
ledger — order, survival, no waste — and buries an old guilt under endless work.
She means to keep the well above half through the summer if it kills her.

**Tomas Vey**, 41, the Well-Keeper, who holds the only key to the well cap and so
is the man everyone argues with. He measures the water to the cup, lies awake
over the level, and quietly leaves Mara a measure he never writes down.

**Ruth Calder**, 34, the best farmer in the valley and the most impatient, who
believes Saltreach will starve on Bellhaven's grain unless it grows its own — and
who wants to cut a second channel to water her fields *now*, drought or no
drought. Eda has told the Commons it would bleed the well dry. Ruth has not let
it go.

**Silas Bran**, 51, the storekeeper, affable and always counting, who came out of
the founding owing the town fund for the goods on his shelves and has been
shaving the debt down with prices marked up just under the threshold of notice.
People are starting to notice.

**Jonah Reyes**, 26, the carpenter, who walked up the dry valley eleven days ago
on a rumour of work, mended a barn roof for nothing, and is trying to decide
whether this breath-held town is worth staying for. He distrusts anyone who tells
him what he owes. Eda watches him like he'll pocket the well.

**Mara Quill**, 67, the healer and the town's memory and its conscience, who
stood beside Eda when the spring was taken and means to see that wrong named
aloud before her chest gives out. Gentle, unyielding, and running out of time.

The well reads seventy-eight this morning. The creek is still fresh. The grain
store holds sixty days. None of it will last the summer untested. Whatever
Saltreach becomes, it begins here — at a well that is not quite enough, built
over a debt no one has paid.

The town holds its breath. Tomorrow it will have to start choosing.
"""


def found_world() -> dict:
    """Write the seed world to JSON state and return a summary for the log."""
    characters = []
    for spec in CHARACTERS:
        stream = MemoryStream()
        for text, importance in spec["memories"]:
            stream.add(day=0, text=text, importance=importance, kind="reflection")
        char = {k: v for k, v in spec.items() if k != "memories"}
        char["memory"] = stream.to_json()
        characters.append(char)

    world.save_town(TOWN)
    world.save_characters(characters)
    world.write_log(0, FOUNDING_STORY)
    return {"town": TOWN["name"], "residents": [c["name"] for c in characters]}
