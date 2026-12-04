"""Seed the Live Kidz database with a realistic centre."""

from __future__ import annotations

import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

from werkzeug.security import generate_password_hash

from app import DB_PATH, STARTER_PASSWORD, app, get_db, _local_generation

random.seed(7)

SCHEMA = Path(__file__).resolve().parent / "schema.sql"


def d(offset: int) -> str:
    return (date.today() + timedelta(days=offset)).isoformat()


def dt(offset_days: int, hour: int, minute: int = 0) -> str:
    return (datetime.now() + timedelta(days=offset_days)).replace(
        hour=hour, minute=minute, second=0, microsecond=0
    ).isoformat(timespec="minutes")


GAMES = [
    dict(code="LK-01", title="Alphabet Adventure", category="Literacy", age_min=2, age_max=6,
         objective="Recognise letters and their sounds.",
         mechanics="Tap the letter named by the narrator. Older children match uppercase and lowercase.",
         content_fields="letter_id, case, audio_key", template="choice", emoji="🔤", colour="purple",
         payload={"items": [
             {"prompt": "Find the letter B", "hint": "B has two bumps, like a butterfly.",
              "options": [{"label": "A", "emoji": "🅰️"}, {"label": "B", "emoji": "🅱️", "correct": True}, {"label": "C", "emoji": "©️"}]},
             {"prompt": "Find the letter S", "hint": "S curves like a snake.",
              "options": [{"label": "M", "emoji": "〽️"}, {"label": "T", "emoji": "➕"}, {"label": "S", "emoji": "💲", "correct": True}]},
             {"prompt": "Match the lowercase b", "hint": "A lowercase b has a tall stick and a bump.",
              "options": [{"label": "b", "emoji": "🅱️", "correct": True}, {"label": "d", "emoji": "🇩"}, {"label": "p", "emoji": "🅿️"}]},
         ]}),
    dict(code="LK-02", title="Phonics Train", category="Literacy", age_min=3, age_max=6,
         objective="Connect initial sounds with familiar words.",
         mechanics="Listen to a sound and choose the matching picture-word carriage.",
         content_fields="phoneme, picture_id, locale", template="choice", emoji="🚂", colour="teal",
         payload={"items": [
             {"prompt": "Which starts with /s/?", "hint": "Ssst — like a snake.",
              "options": [{"label": "Sun", "emoji": "☀️", "correct": True}, {"label": "Cat", "emoji": "🐱"}, {"label": "Bus", "emoji": "🚌"}]},
             {"prompt": "Which starts with /b/?", "hint": "Buh — like a bouncing ball.",
              "options": [{"label": "Fish", "emoji": "🐟"}, {"label": "Ball", "emoji": "⚽", "correct": True}, {"label": "Leaf", "emoji": "🍃"}]},
             {"prompt": "Which starts with /m/?", "hint": "Mmm — like the moon.",
              "options": [{"label": "Moon", "emoji": "🌙", "correct": True}, {"label": "Sun", "emoji": "☀️"}, {"label": "Cup", "emoji": "🥤"}]},
         ]}),
    dict(code="LK-03", title="Missing Letter", category="Literacy", age_min=4, age_max=6,
         objective="Develop early spelling awareness.",
         mechanics="Complete a familiar word by selecting its missing letter.",
         content_fields="word, missing_index, choices", template="choice", emoji="✏️", colour="coral",
         payload={"items": [
             {"prompt": "C _ T", "hint": "A furry pet that says meow.", "options": [{"label": "A", "emoji": "🅰️", "correct": True}, {"label": "O", "emoji": "⭕"}, {"label": "U", "emoji": "🇺"}]},
             {"prompt": "S _ N", "hint": "It shines in the sky.", "options": [{"label": "U", "emoji": "🇺", "correct": True}, {"label": "A", "emoji": "🅰️"}, {"label": "E", "emoji": "🇪"}]},
             {"prompt": "B _ LL", "hint": "You can kick or throw it.", "options": [{"label": "A", "emoji": "🅰️", "correct": True}, {"label": "I", "emoji": "🇮"}, {"label": "O", "emoji": "⭕"}]},
         ]}),
    dict(code="LK-04", title="Picture Word Match", category="Literacy", age_min=3, age_max=6,
         objective="Build vocabulary and word association.",
         mechanics="Hear a word and match it to a picture; older learners read the word.",
         content_fields="word_id, image_id, audio_key", template="choice", emoji="🖼️", colour="sunshine",
         payload={"items": [
             {"prompt": "Find the fish", "hint": "It swims in water.",
              "options": [{"label": "Tree", "emoji": "🌳"}, {"label": "Fish", "emoji": "🐟", "correct": True}, {"label": "Ball", "emoji": "⚽"}]},
             {"prompt": "Find the moon", "hint": "It comes out at night.",
              "options": [{"label": "Moon", "emoji": "🌙", "correct": True}, {"label": "Star", "emoji": "⭐"}, {"label": "Cloud", "emoji": "☁️"}]},
             {"prompt": "Find the shoe", "hint": "You wear it on your foot.",
              "options": [{"label": "Hat", "emoji": "🧢"}, {"label": "Shoe", "emoji": "👟", "correct": True}, {"label": "Cup", "emoji": "🥤"}]},
         ]}),
    dict(code="LK-05", title="Counting Safari", category="Mathematics", age_min=2, age_max=6,
         objective="Count objects with one-to-one correspondence.",
         mechanics="Tap each animal once, then select the total.",
         content_fields="object_count, object_ids, answer", template="count", emoji="🦁", colour="sunshine",
         payload={"items": [
             {"prompt": "Count the lions", "emoji": "🦁", "count": 3, "choices": [2, 3, 4], "answer": 3, "hint": "Touch each lion once as you count."},
             {"prompt": "Count the elephants", "emoji": "🐘", "count": 4, "choices": [3, 4, 5], "answer": 4, "hint": "One, two, three, four."},
             {"prompt": "Count the giraffes", "emoji": "🦒", "count": 2, "choices": [1, 2, 3], "answer": 2, "hint": "Two tall giraffes."},
         ]}),
    dict(code="LK-06", title="Number Train", category="Mathematics", age_min=3, age_max=6,
         objective="Recognise numbers and sequence.",
         mechanics="Place the missing number in a train sequence.",
         content_fields="sequence, gap_index, choices", template="choice", emoji="🚂", colour="purple",
         payload={"items": [
             {"prompt": "1  2  3  _", "hint": "What comes after three?",
              "options": [{"label": "2", "emoji": "2️⃣"}, {"label": "4", "emoji": "4️⃣", "correct": True}, {"label": "5", "emoji": "5️⃣"}]},
             {"prompt": "5  _  7", "hint": "Count between five and seven.",
              "options": [{"label": "4", "emoji": "4️⃣"}, {"label": "6", "emoji": "6️⃣", "correct": True}, {"label": "8", "emoji": "8️⃣"}]},
             {"prompt": "8  9  _", "hint": "The next number has two digits.",
              "options": [{"label": "7", "emoji": "7️⃣"}, {"label": "10", "emoji": "🔟", "correct": True}, {"label": "11", "emoji": "1️⃣1️⃣"}]},
         ]}),
    dict(code="LK-07", title="Little Shopkeeper", category="Mathematics", age_min=4, age_max=6,
         objective="Practise quantities and simple addition.",
         mechanics="Fill a pretend basket with the requested number of items. No real purchases.",
         content_fields="basket_target, item_counts", template="count", emoji="🧺", colour="teal",
         payload={"items": [
             {"prompt": "Put 2 apples in the basket", "emoji": "🍎", "count": 2, "choices": [1, 2, 3], "answer": 2, "hint": "Tap two apples."},
             {"prompt": "Put 3 oranges in the basket", "emoji": "🍊", "count": 3, "choices": [2, 3, 4], "answer": 3, "hint": "Tap three oranges."},
             {"prompt": "Put 4 pears in the basket", "emoji": "🍐", "count": 4, "choices": [3, 4, 5], "answer": 4, "hint": "Tap four pears."},
         ]}),
    dict(code="LK-08", title="Pattern Detective", category="Mathematics", age_min=3, age_max=6,
         objective="Identify and extend repeating patterns.",
         mechanics="Choose the next shape or colour in a repeating sequence.",
         content_fields="pattern_tokens, next_token", template="pattern", emoji="🔍", colour="coral",
         payload={"items": [
             {"prompt": "What comes next?", "sequence": ["🔵", "🟥", "🔵"], "options": ["🔵", "🟥", "🔺"], "answer": "🟥", "hint": "The pattern repeats blue, red."},
             {"prompt": "What comes next?", "sequence": ["🟡", "🟢", "🟡"], "options": ["🟢", "🟡", "🔵"], "answer": "🟢", "hint": "Yellow, green, yellow, …"},
             {"prompt": "What comes next?", "sequence": ["⭐", "⭐", "🌙", "⭐", "⭐"], "options": ["⭐", "🌙", "☀️"], "answer": "🌙", "hint": "Two stars then a moon."},
         ]}),
    dict(code="LK-09", title="Animal Kingdom", category="Science & discovery", age_min=1, age_max=6,
         objective="Recognise animals and their habitats.",
         mechanics="Tap an animal to hear its name; older children match it to a habitat.",
         content_fields="animal_id, habitat_id, sound", template="choice", emoji="🐘", colour="teal",
         payload={"items": [
             {"prompt": "Where does a fish live?", "hint": "It swims all day.",
              "options": [{"label": "Farm", "emoji": "🚜"}, {"label": "Ocean", "emoji": "🌊", "correct": True}, {"label": "Forest", "emoji": "🌳"}]},
             {"prompt": "Where does a lion live?", "hint": "Lions love wide grassy plains.",
              "options": [{"label": "Ocean", "emoji": "🌊"}, {"label": "Savanna", "emoji": "🦁", "correct": True}, {"label": "Farm", "emoji": "🚜"}]},
             {"prompt": "Where does a penguin live?", "hint": "Penguins like it cold.",
              "options": [{"label": "Desert", "emoji": "🏜️"}, {"label": "Ice", "emoji": "🧊", "correct": True}, {"label": "Forest", "emoji": "🌳"}]},
         ]}),
    dict(code="LK-10", title="Weather Explorer", category="Science & discovery", age_min=2, age_max=6,
         objective="Recognise weather and suitable clothing.",
         mechanics="Select the picture matching the weather, then choose appropriate clothing.",
         content_fields="weather_id, clothing_ids", template="choice", emoji="🌦️", colour="purple",
         payload={"items": [
             {"prompt": "Find the rainy day", "hint": "You might need an umbrella.",
              "options": [{"label": "Sunny", "emoji": "☀️"}, {"label": "Rainy", "emoji": "🌧️", "correct": True}, {"label": "Windy", "emoji": "🌬️"}]},
             {"prompt": "What do we wear in the sun?", "hint": "It keeps the sun off your face.",
              "options": [{"label": "Coat", "emoji": "🧥"}, {"label": "Hat", "emoji": "🧢", "correct": True}, {"label": "Boots", "emoji": "🥾"}]},
             {"prompt": "Which picture shows a storm?", "hint": "Look for lightning.",
              "options": [{"label": "Storm", "emoji": "⛈️", "correct": True}, {"label": "Snow", "emoji": "❄️"}, {"label": "Rainbow", "emoji": "🌈"}]},
         ]}),
    dict(code="LK-11", title="Space Adventure", category="Science & discovery", age_min=3, age_max=6,
         objective="Explore the Sun, Moon and planets.",
         mechanics="Follow a narrated picture prompt and select a celestial object.",
         content_fields="object_id, fact_audio", template="choice", emoji="🚀", colour="purple",
         payload={"items": [
             {"prompt": "Find our home planet", "hint": "It is blue and green.",
              "options": [{"label": "Sun", "emoji": "☀️"}, {"label": "Moon", "emoji": "🌙"}, {"label": "Earth", "emoji": "🌍", "correct": True}]},
             {"prompt": "Which is our star?", "hint": "It gives us light and warmth.",
              "options": [{"label": "Sun", "emoji": "☀️", "correct": True}, {"label": "Earth", "emoji": "🌍"}, {"label": "Moon", "emoji": "🌙"}]},
             {"prompt": "What orbits the Earth?", "hint": "You can see it at night.",
              "options": [{"label": "Moon", "emoji": "🌙", "correct": True}, {"label": "Sun", "emoji": "☀️"}, {"label": "Comet", "emoji": "☄️"}]},
         ]}),
    dict(code="LK-12", title="Growing Garden", category="Science & discovery", age_min=2, age_max=6,
         objective="Understand basic plant needs and growth.",
         mechanics="Choose water or sunlight and arrange growth stages in order.",
         content_fields="stage_ids, resource_ids", template="sequence", emoji="🌱", colour="teal",
         payload={"items": [
             {"prompt": "Put the plant stages in order", "hint": "Every plant starts as a seed.",
              "items": [{"label": "Seed", "emoji": "🌰"}, {"label": "Sprout", "emoji": "🌱"}, {"label": "Flower", "emoji": "🌻"}],
              "correct": ["Seed", "Sprout", "Flower"]},
             {"prompt": "What does a plant need first?", "hint": "It comes in a watering can.",
              "items": [{"label": "Water", "emoji": "💧"}, {"label": "Sunlight", "emoji": "☀️"}, {"label": "Soil", "emoji": "🟫"}],
              "correct": ["Water", "Sunlight", "Soil"]},
         ]}),
    dict(code="LK-13", title="Little Picasso", category="Creativity", age_min=1, age_max=6,
         objective="Explore colour and expressive mark-making.",
         mechanics="Choose a colour and draw freely on a large canvas; save only with adult approval.",
         content_fields="palette, strokes, save_consent", template="canvas", emoji="🎨", colour="coral",
         payload={"items": [
             {"prompt": "Make your own picture", "hint": "Choose a colour and draw with your finger or mouse.",
              "palette": ["#5638A5", "#087E83", "#FFD166", "#FF826E", "#1F2937"]},
         ]}),
    dict(code="LK-14", title="Music Maker", category="Creativity", age_min=1, age_max=6,
         objective="Explore rhythm and sound.",
         mechanics="Tap illustrated instruments; older children repeat a short rhythm.",
         content_fields="instrument_id, rhythm_events", template="rhythm", emoji="🥁", colour="sunshine",
         payload={"items": [
             {"prompt": "Tap the rhythm: drum, drum, bell", "hint": "Listen first, then copy.",
              "sequence": ["Drum", "Drum", "Bell"],
              "instruments": [{"label": "Drum", "emoji": "🥁"}, {"label": "Bell", "emoji": "🔔"}, {"label": "Piano", "emoji": "🎹"}]},
         ]}),
    dict(code="LK-15", title="Build a House", category="Creativity", age_min=3, age_max=6,
         objective="Explore shapes and spatial relationships.",
         mechanics="Place large pieces into a house outline using drag or tap-to-place.",
         content_fields="piece_id, target_slot", template="placement", emoji="🏠", colour="purple",
         payload={"items": [
             {"prompt": "Choose a piece to build the house", "hint": "The roof goes on top.",
              "slots": [{"label": "Roof", "emoji": "🔺"}, {"label": "Wall", "emoji": "🟫"}, {"label": "Door", "emoji": "🚪"}],
              "pieces": [{"label": "Roof", "emoji": "🔺"}, {"label": "Wall", "emoji": "🟫"}, {"label": "Door", "emoji": "🚪"}]},
         ]}),
    dict(code="LK-16", title="Dress the Character", category="Creativity", age_min=2, age_max=6,
         objective="Practise choice and everyday clothing vocabulary.",
         mechanics="Choose clothing for a weather or activity prompt, without gender rules.",
         content_fields="scenario_id, garment_ids", template="multi", emoji="🧥", colour="teal",
         payload={"items": [
             {"prompt": "Dress for a rainy day", "hint": "Pick everything that keeps you dry and warm.",
              "options": [{"label": "Coat", "emoji": "🧥", "correct": True}, {"label": "Boots", "emoji": "🥾", "correct": True},
                          {"label": "Hat", "emoji": "🧢", "correct": True}, {"label": "Sunglasses", "emoji": "🕶️"}]},
             {"prompt": "Dress for a sunny day", "hint": "Pick things that keep you cool and protected.",
              "options": [{"label": "T-shirt", "emoji": "👕", "correct": True}, {"label": "Shorts", "emoji": "🩳", "correct": True},
                          {"label": "Sun hat", "emoji": "👒", "correct": True}, {"label": "Raincoat", "emoji": "🧥"}]},
         ]}),
    dict(code="LK-17", title="Emotion Explorer", category="Social & emotional", age_min=2, age_max=6,
         objective="Recognise and name common emotions.",
         mechanics="Match a narrated situation to a possible feeling; accept multiple reasonable answers.",
         content_fields="scenario_id, accepted_emotions", template="multi", emoji="😊", colour="sunshine",
         payload={"items": [
             {"prompt": "A friend shares their favourite toy. How might they feel?", "hint": "More than one feeling can fit.",
              "options": [{"label": "Happy", "emoji": "😊", "correct": True}, {"label": "Proud", "emoji": "🥰", "correct": True},
                          {"label": "Angry", "emoji": "😠"}, {"label": "Sad", "emoji": "😢"}]},
             {"prompt": "A loud noise surprises the class. How might a child feel?", "hint": "It is okay to feel more than one thing.",
              "options": [{"label": "Worried", "emoji": "😟", "correct": True}, {"label": "Surprised", "emoji": "😮", "correct": True},
                          {"label": "Excited", "emoji": "🤩", "correct": True}, {"label": "Sleepy", "emoji": "😴"}]},
         ]}),
    dict(code="LK-18", title="Kindness Adventure", category="Social & emotional", age_min=3, age_max=6,
         objective="Explore empathy and helpful choices.",
         mechanics="Choose a helpful response in a short illustrated story and hear gentle feedback.",
         content_fields="scenario_id, response_ids", template="choice", emoji="💛", colour="coral",
         payload={"items": [
             {"prompt": "A friend needs help carrying a heavy box. What could you do?", "hint": "Kind hands make light work.",
              "options": [{"label": "Help", "emoji": "🤝", "correct": True}, {"label": "Walk away", "emoji": "🚶"}, {"label": "Laugh", "emoji": "😆"}]},
             {"prompt": "Someone is sitting alone at lunch. What could you do?", "hint": "Everyone likes to be included.",
              "options": [{"label": "Ask them to join you", "emoji": "🙋", "correct": True}, {"label": "Ignore them", "emoji": "🙈"}, {"label": "Take their seat", "emoji": "💺"}]},
         ]}),
    dict(code="LK-19", title="Healthy Habits", category="Social & emotional", age_min=2, age_max=6,
         objective="Learn everyday hygiene and care routines.",
         mechanics="Choose the next step in a handwashing or toothbrushing story.",
         content_fields="routine_id, step_ids", template="sequence", emoji="🧼", colour="teal",
         payload={"items": [
             {"prompt": "Put the handwashing steps in order", "hint": "Soap first, then rinse, then dry.",
              "items": [{"label": "Soap", "emoji": "🧼"}, {"label": "Rinse", "emoji": "💧"}, {"label": "Dry", "emoji": "🧻"}],
              "correct": ["Soap", "Rinse", "Dry"]},
             {"prompt": "Put the toothbrushing steps in order", "hint": "Brush before you rinse.",
              "items": [{"label": "Brush", "emoji": "🪥"}, {"label": "Rinse", "emoji": "🥛"}, {"label": "Smile", "emoji": "😁"}],
              "correct": ["Brush", "Rinse", "Smile"]},
         ]}),
    dict(code="LK-20", title="Daily Routine Challenge", category="Social & emotional", age_min=2, age_max=6,
         objective="Understand familiar daily sequences.",
         mechanics="Arrange picture cards into a plausible daily routine; allow family variation.",
         content_fields="routine_cards, valid_orders", template="sequence", emoji="🌞", colour="sunshine",
         payload={"items": [
             {"prompt": "What might happen first in the morning?", "hint": "We start by getting out of bed.",
              "items": [{"label": "Wake", "emoji": "🌅"}, {"label": "Eat", "emoji": "🥣"}, {"label": "Play", "emoji": "🧸"}],
              "correct": ["Wake", "Eat", "Play"]},
             {"prompt": "Put the bedtime routine in order", "hint": "Bath, then story, then sleep.",
              "items": [{"label": "Bath", "emoji": "🛁"}, {"label": "Story", "emoji": "📖"}, {"label": "Sleep", "emoji": "😴"}],
              "correct": ["Bath", "Story", "Sleep"]},
         ]}),
    dict(code="LK-21", title="Puzzle World", category="Logical thinking", age_min=2, age_max=6,
         objective="Develop visual matching and spatial skills.",
         mechanics="Fit large picture pieces into matching spaces; increase piece count gradually.",
         content_fields="puzzle_id, piece_positions", template="placement", emoji="🧩", colour="purple",
         payload={"items": [
             {"prompt": "Complete the picture", "hint": "Match each piece to its space.",
              "slots": [{"label": "Piece 1", "emoji": "1️⃣"}, {"label": "Piece 2", "emoji": "2️⃣"}, {"label": "Piece 3", "emoji": "3️⃣"}],
              "pieces": [{"label": "Piece 1", "emoji": "1️⃣"}, {"label": "Piece 2", "emoji": "2️⃣"}, {"label": "Piece 3", "emoji": "3️⃣"}]},
         ]}),
    dict(code="LK-22", title="Maze Adventure", category="Logical thinking", age_min=3, age_max=6,
         objective="Practise planning and direction.",
         mechanics="Guide a friendly character along a simple path using taps or arrows.",
         content_fields="grid, start, goal, moves", template="grid", emoji="🗺️", colour="teal",
         payload={"items": [
             {"prompt": "Help the character reach home", "hint": "Go right along the bottom, then up the right side.",
              "size": 4, "start": [3, 0], "goal": [0, 3], "walls": [[1, 1], [1, 2], [2, 0]]},
         ]}),
    dict(code="LK-23", title="Spot the Difference", category="Logical thinking", age_min=3, age_max=6,
         objective="Practise observation and attention.",
         mechanics="Compare two simple scenes and tap a changed object; offer a hint when needed.",
         content_fields="scene_pair, difference_regions", template="spot", emoji="🔎", colour="coral",
         payload={"items": [
             {"prompt": "Find what changed", "hint": "Look at the middle of the picture.",
              "left": ["🌳", "☀️", "⚽", "🐦"], "right": ["🌳", "☀️", "🏀", "🐦"], "diff": 2},
             {"prompt": "Find what changed", "hint": "One animal changed colour.",
              "left": ["🐱", "🌷", "🏠", "🌤️"], "right": ["🐶", "🌷", "🏠", "🌤️"], "diff": 0},
         ]}),
    dict(code="LK-24", title="Treasure Hunt", category="Logical thinking", age_min=3, age_max=6,
         objective="Follow clues and solve simple problems.",
         mechanics="Listen to a clue and select a matching object in a friendly illustrated scene.",
         content_fields="clue_id, target_id, scene_id", template="choice", emoji="🏴‍☠️", colour="sunshine",
         payload={"items": [
             {"prompt": "Find the yellow star", "hint": "It shines in the sky.",
              "options": [{"label": "Box", "emoji": "📦"}, {"label": "Star", "emoji": "⭐", "correct": True}, {"label": "Key", "emoji": "🔑"}]},
             {"prompt": "Find the key", "hint": "It opens a treasure chest.",
              "options": [{"label": "Key", "emoji": "🔑", "correct": True}, {"label": "Map", "emoji": "🗺️"}, {"label": "Coin", "emoji": "🪙"}]},
             {"prompt": "Find the red box", "hint": "Look for the colour red.",
              "options": [{"label": "Blue box", "emoji": "🟦"}, {"label": "Red box", "emoji": "🟥", "correct": True}, {"label": "Green box", "emoji": "🟩"}]},
         ]}),
]


def main():
    if DB_PATH.exists():
        DB_PATH.unlink()
    with app.app_context():
        db = get_db()
        db.executescript(SCHEMA.read_text(encoding="utf-8"))
        db.commit()

        pw = generate_password_hash(STARTER_PASSWORD)
        cur = db.cursor()

        cur.execute("INSERT INTO tenant (name, plan, status) VALUES (?,?,?)",
                    ("Live Kidz Group", "growth", "active"))
        tenant_id = cur.lastrowid
        cur.execute(
            "INSERT INTO centre (tenant_id, name, address, phone, email, registration, hours) VALUES (?,?,?,?,?,?,?)",
            (tenant_id, "Little Stars Crèche", "14 Acacia Lane, Rosebank, Johannesburg, 2196",
             "+27 11 447 8820", "hello@littlestars.co.za", "ECD-2019-4471",
             "Monday–Friday, 06:30–17:30"),
        )
        centre_id = cur.lastrowid

        def add_user(role, first, last, email, phone="", title="", tenant=tenant_id, centre=centre_id):
            cur.execute(
                "INSERT INTO user (tenant_id, centre_id, role, first_name, last_name, email, phone, password_hash, job_title) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (tenant, centre, role, first, last, email, phone, pw, title),
            )
            return cur.lastrowid

        platform_id = add_user("platform_admin", "Neo", "Mabaso", "platform@livekidz.co.za",
                               "+27 82 555 0100", "Platform administrator", tenant=None, centre=None)
        admin_id = add_user("centre_admin", "Thandi", "Mokoena", "admin@livekidz.co.za",
                            "+27 82 555 0111", "Centre principal")
        teacher1 = add_user("teacher", "Naledi", "Dlamini", "teacher@livekidz.co.za",
                            "+27 83 555 0122", "Lead teacher · Rainbow Rascals")
        teacher2 = add_user("teacher", "Sipho", "Ndlovu", "sipho@livekidz.co.za",
                            "+27 84 555 0133", "Teacher · Little Lions")
        teacher3 = add_user("teacher", "Anisha", "Pillay", "anisha@livekidz.co.za",
                            "+27 81 555 0144", "Teacher · Big Explorers")

        parents = {}
        parent_rows = [
            ("Lerato", "Khumalo", "parent@livekidz.co.za", "+27 82 555 0201"),
            ("Michael", "van Wyk", "michael@example.com", "+27 83 555 0202"),
            ("Priya", "Naidoo", "priya@example.com", "+27 84 555 0203"),
            ("Themba", "Mahlangu", "themba@example.com", "+27 82 555 0204"),
            ("Fatima", "Jacobs", "fatima@example.com", "+27 83 555 0205"),
            ("Sarah", "Botha", "sarah@example.com", "+27 84 555 0206"),
        ]
        for first, last, email, phone in parent_rows:
            parents[email] = add_user("parent", first, last, email, phone, "Parent / guardian")

        classes = {}
        for name, age_group, capacity, teacher, room, colour in [
            ("Busy Bees", "1–2 years", 10, teacher2, "Room 1", "sunshine"),
            ("Little Lions", "2–3 years", 14, teacher2, "Room 2", "teal"),
            ("Rainbow Rascals", "3–4 years", 16, teacher1, "Room 3", "coral"),
            ("Smart Owls", "4–5 years", 18, teacher1, "Room 4", "purple"),
            ("Big Explorers", "5–6 years", 18, teacher3, "Room 5", "teal"),
        ]:
            cur.execute(
                "INSERT INTO classroom (centre_id, name, age_group, capacity, teacher_id, room, colour) VALUES (?,?,?,?,?,?,?)",
                (centre_id, name, age_group, capacity, teacher, room, colour),
            )
            classes[name] = cur.lastrowid

        child_rows = [
            ("Amara", "Khumalo", "2021-03-12", "Smart Owls", "F", "", "", "Lerato Khumalo · +27 82 555 0201", 1),
            ("Kganya", "Khumalo", "2023-08-02", "Little Lions", "M", "Mild lactose sensitivity", "Avoid large dairy portions", "Lerato Khumalo · +27 82 555 0201", 1),
            ("Liam", "van Wyk", "2022-11-20", "Rainbow Rascals", "M", "Peanuts (severe) · tree nuts", "EpiPen stored in office; care plan on file", "Michael van Wyk · +27 83 555 0202", 1),
            ("Naledi", "Mahlangu", "2020-06-15", "Big Explorers", "F", "", "", "Themba Mahlangu · +27 82 555 0204", 1),
            ("Thato", "Molefe", "2021-01-30", "Smart Owls", "M", "", "", "Dineo Molefe · +27 82 555 0301", 0),
            ("Zuri", "Naidoo", "2023-02-14", "Little Lions", "F", "Egg allergy", "No egg-based snacks", "Priya Naidoo · +27 84 555 0203", 1),
            ("Sipho", "Dube", "2022-09-09", "Rainbow Rascals", "M", "", "", "Bongani Dube · +27 82 555 0302", 0),
            ("Ayanda", "Nkosi", "2020-12-05", "Big Explorers", "F", "", "Asthma inhaler in bag", "Zanele Nkosi · +27 82 555 0303", 1),
            ("Noah", "Botha", "2021-07-22", "Smart Owls", "M", "", "", "Sarah Botha · +27 84 555 0206", 1),
            ("Imani", "Jacobs", "2023-05-18", "Little Lions", "F", "", "", "Fatima Jacobs · +27 83 555 0205", 1),
            ("Katlego", "Sithole", "2022-04-03", "Rainbow Rascals", "M", "Sesame", "Check snack labels", "Palesa Sithole · +27 82 555 0304", 1),
            ("Ella", "Pretorius", "2021-10-11", "Smart Owls", "F", "", "", "Annelie Pretorius · +27 82 555 0305", 1),
            ("Bongani", "Zulu", "2020-08-27", "Big Explorers", "M", "", "", "Sifiso Zulu · +27 82 555 0306", 0),
            ("Lily", "Adams", "2023-11-30", "Busy Bees", "F", "", "", "Chantal Adams · +27 82 555 0307", 1),
            ("Joshua", "Mbeki", "2024-06-10", "Busy Bees", "M", "Dairy allergy", "Oat milk provided", "Nomsa Mbeki · +27 82 555 0308", 0),
        ]
        children = {}
        for first, last, dob, cls, gender, allergies, medical, emergency, consent in child_rows:
            cur.execute(
                "INSERT INTO child (tenant_id, centre_id, classroom_id, first_name, last_name, dob, age_group, gender, "
                "allergies, medical_notes, emergency_contact, photo_consent, enrolled_on) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (tenant_id, centre_id, classes[cls], first, last, dob, cls,
                 gender, allergies, medical, emergency, consent, d(-180)),
            )
            # use the classroom's real age group
            cur.execute("UPDATE child SET age_group=(SELECT age_group FROM classroom WHERE id=?) WHERE id=?",
                        (classes[cls], cur.lastrowid))
            children[f"{first} {last}"] = cur.lastrowid

        links = [
            ("parent@livekidz.co.za", "Amara Khumalo", "Mother", 1),
            ("parent@livekidz.co.za", "Kganya Khumalo", "Mother", 1),
            ("michael@example.com", "Liam van Wyk", "Father", 1),
            ("priya@example.com", "Zuri Naidoo", "Mother", 1),
            ("themba@example.com", "Naledi Mahlangu", "Father", 1),
            ("fatima@example.com", "Imani Jacobs", "Mother", 1),
            ("sarah@example.com", "Noah Botha", "Mother", 1),
        ]
        for email, child_name, relationship, primary in links:
            cur.execute(
                "INSERT INTO guardian_child (user_id, child_id, relationship, is_primary, verified, authorised_pickup) "
                "VALUES (?,?,?,?,1,1)",
                (parents[email], children[child_name], relationship, primary),
            )

        cur.execute("INSERT INTO fee_plan (tenant_id, name, amount_cents, billing_cycle, description) VALUES (?,?,?,?,?)",
                    (tenant_id, "Full day", 320000, "monthly", "06:30–17:30, meals and learning materials included"))
        plan_full = cur.lastrowid
        cur.execute("INSERT INTO fee_plan (tenant_id, name, amount_cents, billing_cycle, description) VALUES (?,?,?,?,?)",
                    (tenant_id, "Half day", 245000, "monthly", "06:30–13:00, morning snack and lunch included"))
        plan_half = cur.lastrowid

        for name, child_id in children.items():
            plan = plan_half if name in ("Lily Adams", "Joshua Mbeki", "Kganya Khumalo") else plan_full
            cur.execute("INSERT INTO enrolment (child_id, classroom_id, fee_plan_id, start_date) VALUES (?,?,?,?)",
                        (child_id, cur.execute("SELECT classroom_id FROM child WHERE id=?", (child_id,)).fetchone()[0],
                         plan, d(-180)))

        # Invoices for the last three months
        month_names = []
        cursor_date = date.today().replace(day=1)
        for i in range(3):
            m = (cursor_date - timedelta(days=i * 30)).replace(day=1)
            month_names.append(m.strftime("%B %Y"))
        for idx, name in enumerate(children):
            child_id = children[name]
            plan = plan_half if name in ("Lily Adams", "Joshua Mbeki", "Kganya Khumalo") else plan_full
            amount = 245000 if plan == plan_half else 320000
            for i, period in enumerate(month_names):
                due = (cursor_date - timedelta(days=i * 30)).replace(day=7)
                status = "paid" if i > 0 else ("overdue" if idx % 4 == 0 else "due")
                cur.execute(
                    "INSERT INTO invoice (child_id, period, description, amount_cents, due_date, status) VALUES (?,?,?,?,?,?)",
                    (child_id, period, f"{'Half day' if plan == plan_half else 'Full day'} care — {period}",
                     amount, due.isoformat(), status),
                )
                inv_id = cur.lastrowid
                if status == "paid":
                    cur.execute(
                        "INSERT INTO payment (invoice_id, amount_cents, method, reference, paid_at, recorded_by) "
                        "VALUES (?,?,?,?,?,?)",
                        (inv_id, amount, "EFT", f"INV-{inv_id:04d}", dt(-20 - i * 5, 10), admin_id),
                    )

        # Attendance for the last 20 weekdays + today
        days = []
        offset = 0
        while len(days) < 21:
            day = date.today() - timedelta(days=offset)
            if day.weekday() < 5:
                days.append(day)
            offset += 1
        days.reverse()
        for name, child_id in children.items():
            for i, day in enumerate(days):
                if day == date.today():
                    continue
                roll = random.random()
                if roll < 0.06:
                    status, check_in, check_out = "absent", None, None
                elif roll < 0.14:
                    status, check_in, check_out = "late", "08:35", "16:45"
                else:
                    status, check_in, check_out = "present", "07:20" if random.random() < 0.6 else "07:55", "16:30" if random.random() < 0.5 else "17:05"
                cur.execute(
                    "INSERT INTO attendance (child_id, day, check_in, check_out, status, recorded_by) VALUES (?,?,?,?,?,?)",
                    (child_id, day.isoformat(), check_in, check_out, status, teacher1),
                )
        # Today: mixed live register
        for idx, (name, child_id) in enumerate(children.items()):
            if idx == 3:
                status, check_in, check_out = "absent", None, None
            elif idx < 10:
                status, check_in, check_out = "present", f"07:{20 + idx:02d}", None
            elif idx == 10:
                status, check_in, check_out = "late", "08:40", None
            else:
                status, check_in, check_out = "expected", None, None
            cur.execute(
                "INSERT INTO attendance (child_id, day, check_in, check_out, status, recorded_by) VALUES (?,?,?,?,?,?)",
                (child_id, date.today().isoformat(), check_in, check_out, status, teacher1),
            )

        # Today's care log
        care = [
            ("Amara Khumalo", "Meal", "Breakfast: porridge, banana and milk (08:10)"),
            ("Amara Khumalo", "Learning", "Colour hunt in the garden — found 6 yellow leaves"),
            ("Kganya Khumalo", "Nap", "Slept 12:10–13:05, settled easily"),
            ("Zuri Naidoo", "Meal", "Lunch: rice, chicken and carrots (12:00)"),
            ("Liam van Wyk", "Care note", "Applied sunscreen before outdoor play"),
            ("Imani Jacobs", "Nap", "Rested quietly with her blanket"),
            ("Lily Adams", "Meal", "Morning snack: apple slices and oat biscuit"),
        ]
        for name, kind, detail in care:
            cur.execute("INSERT INTO daily_care (child_id, day, entry_type, detail, recorded_by) VALUES (?,?,?,?,?)",
                        (children[name], date.today().isoformat(), kind, detail, teacher1))

        # Modules and lessons
        modules = {}
        module_specs = [
            ("Colours & Shapes", "Rainbow Rascals", "World of colour", "Term 4", "3–4 years", "published",
             "Recognise basic colours and shapes through play.", "A playful two-week exploration of colour, shape and pattern.",
             d(-14), d(7), "coral"),
            ("Farm Animals", "Little Lions", "On the farm", "Term 4", "2–3 years", "published",
             "Name familiar farm animals and the sounds they make.", "Songs, sensory play and a pretend farm visit.",
             d(-10), d(10), "teal"),
            ("My Family", "Smart Owls", "Belonging", "Term 4", "4–5 years", "published",
             "Talk about family, helpers and belonging.", "Stories, portraits and a sharing circle about the people who care for us.",
             d(-7), d(14), "purple"),
            ("Weather Watchers", "Smart Owls", "Seasons", "Term 1", "4–5 years", "draft",
             "Observe and describe daily weather.", "A daily weather chart with clothing and safety discussions.",
             d(7), d(28), "teal"),
            ("Growing Things", "Big Explorers", "Life cycles", "Term 1", "5–6 years", "review",
             "Understand what plants need to grow.", "Bean sprouts, garden tools and a growing journal.",
             d(10), d(31), "sunshine"),
            ("Friendship & Feelings", "Rainbow Rascals", "Kind hands", "Term 4", "3–4 years", "published",
             "Name feelings and practise kind responses.", "Puppet stories, emotion faces and a kindness tree.",
             d(-5), d(16), "coral"),
        ]
        for title, cls, theme, term, age_group, status, objective, desc, start, end, colour in module_specs:
            cur.execute(
                "INSERT INTO module (centre_id, classroom_id, title, theme, term, age_group, objective, description, "
                "status, created_by, start_date, end_date, colour, published_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (centre_id, classes[cls], title, theme, term, age_group, objective, desc, status,
                 teacher1 if cls in ("Rainbow Rascals", "Smart Owls") else teacher2,
                 start, end, colour, dt(-5, 9) if status == "published" else None),
            )
            modules[title] = cur.lastrowid

        lesson_specs = {
            "Colours & Shapes": [
                ("Colour hunt", "Find three things of each colour around the room.", "Monday", "Colour cards, baskets", "Find three shapes together at home.", "Let children lead; record the colours they name."),
                ("Shape sorting", "Sort foam shapes into hoops and name them.", "Tuesday", "Foam shapes, hoops", "Look for circles and squares in the kitchen.", "Model the vocabulary: sides, corners, round."),
                ("Rainbow painting", "Mix primary colours and paint a class rainbow.", "Wednesday", "Washable paint, paper, aprons", "Paint with water outside.", "Photograph the process, not only the product."),
                ("Shape picnic", "Make pretend sandwiches using shape cutters.", "Thursday", "Play dough, shape cutters", "Bake shape biscuits together.", "Check allergy list before food activities."),
            ],
            "Farm Animals": [
                ("Animal sounds", "Sing Old MacDonald and match animal puppets.", "Monday", "Puppets, speaker", "Make an animal sound at bath time.", "Give every child a turn to choose."),
                ("Farm corner", "Build a pretend farm with blocks and animals.", "Tuesday", "Blocks, animal figures", "Draw your favourite farm animal.", "Support sharing and turn-taking."),
                ("Counting chicks", "Count and sort baby animals.", "Wednesday", "Counting chicks, baskets", "Count five toys at home.", "Use one-to-one touch counting."),
            ],
            "My Family": [
                ("Family portraits", "Draw the people who live with you.", "Monday", "Paper, crayons", "Talk about a family photo.", "Families come in many shapes; keep language open."),
                ("Who helps us", "Match helpers to the places they work.", "Wednesday", "Helper cards", "Name one helper in your street.", "Include community helpers beyond the home."),
                ("The story of my name", "Share who chose your name and what it means.", "Friday", "Family note sent home", "Ask a grown-up about your name.", "Invite, never require, sharing."),
            ],
            "Weather Watchers": [
                ("Weather chart", "Record today's weather with symbols.", "Monday", "Chart, velcro symbols", "Look at the sky together.", "Draft module — needs educator review."),
                ("Rainy day clothing", "Sort clothing for rain and sun.", "Tuesday", "Clothing cards", "Choose tomorrow's clothes.", "Check for cultural and family variation."),
            ],
            "Growing Things": [
                ("Bean sprout", "Plant a bean and predict what happens.", "Monday", "Beans, jars, cotton wool", "Water a plant at home.", "Review before publishing."),
                ("Garden tools", "Explore tools safely with an adult.", "Wednesday", "Trowels, watering cans", "Help in the garden.", "Risk assessment required."),
            ],
            "Friendship & Feelings": [
                ("Emotion faces", "Match faces to feelings and practise naming them.", "Monday", "Emotion cards, mirror", "Name a feeling at dinner.", "Accept more than one reasonable answer."),
                ("Kind hands", "Role-play helping a friend.", "Tuesday", "Puppets", "Do one kind thing today.", "Praise the action, not the child."),
                ("Sharing circle", "Pass a talking stick and share news.", "Thursday", "Talking stick", "Ask: what made you smile?", "Allow pass; never force sharing."),
            ],
        }
        for title, lessons in lesson_specs.items():
            for pos, (lt, desc, day, res, home, notes) in enumerate(lessons):
                cur.execute(
                    "INSERT INTO lesson (module_id, title, description, day_label, resources, home_activity, teacher_notes, position) "
                    "VALUES (?,?,?,?,?,?,?,?)",
                    (modules[title], lt, desc, day, res, home, notes, pos),
                )

        # Learning videos (one lesson link, one module link)
        colour_lesson = cur.execute(
            "SELECT id FROM lesson WHERE module_id=? AND title='Colour hunt'", (modules["Colours & Shapes"],)
        ).fetchone()[0]
        media_rows = [
            (modules["Colours & Shapes"], colour_lesson, "link", "Watch: colour hunt model",
             "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4", None, None),
            (modules["Colours & Shapes"], None, "link", "Colour songs for the circle",
             "https://www.youtube.com/watch?v=colours-and-shapes", None, None),
            (modules["Farm Animals"], None, "link", "Farm animal movement clip",
             "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.webm", None, None),
        ]
        for module_id, lesson_id, kind, title, url, file_path, mime in media_rows:
            cur.execute(
                "INSERT INTO lesson_media (module_id, lesson_id, kind, title, url, file_path, mime_type, created_by) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (module_id, lesson_id, kind, title, url, file_path, mime, teacher1),
            )

        # Generative studio drafts (ready to review and apply)
        module_row = cur.execute("SELECT * FROM module WHERE id=?", (modules["Farm Animals"],)).fetchone()
        game_draft = _local_generation("game", "A counting game about farm animals", module_row,
                                       "Mathematics", 2, 3)
        lesson_row = cur.execute("SELECT * FROM module WHERE id=?", (modules["Weather Watchers"],)).fetchone()
        lesson_draft = _local_generation("lesson", "A rainy-day lesson about weather clothing", lesson_row,
                                         "Science & discovery", 4, 5)
        for module_id, kind, prompt, output in [
            (modules["Farm Animals"], "game", "A counting game about farm animals", game_draft),
            (modules["Weather Watchers"], "lesson", "A rainy-day lesson about weather clothing", lesson_draft),
        ]:
            cur.execute(
                "INSERT INTO ai_generation (centre_id, module_id, kind, prompt, title, summary, payload, model, created_by) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (centre_id, module_id, kind, prompt, output.get("title", "Draft"), output.get("summary", ""),
                 json.dumps(output), "offline-template", teacher1),
            )

        # Material requirements
        reqs = [
            ("Colours & Shapes", None, "Paper and washable crayons", "1 pack", d(2), "pending"),
            ("Colours & Shapes", "Liam van Wyk", "Old shirt for painting", "1", d(1), "ready"),
            ("Colours & Shapes", "Katlego Sithole", "Old shirt for painting", "1", d(1), "pending"),
            ("Colours & Shapes", "Sipho Dube", "Old shirt for painting", "1", d(1), "pending"),
            ("Farm Animals", None, "Empty egg carton", "1", d(4), "pending"),
            ("My Family", None, "A family photo (returned safely)", "1", d(3), "ready"),
            ("Friendship & Feelings", None, "A soft toy for sharing circle", "1", d(5), "pending"),
        ]
        for title, child_name, item, qty, due, status in reqs:
            cur.execute(
                "INSERT INTO material_requirement (module_id, child_id, classroom_id, item, quantity, due_date, status, "
                "acknowledged_at, acknowledged_by) VALUES (?,?,?,?,?,?,?,?,?)",
                (modules[title], children.get(child_name), classes[{"Colours & Shapes": "Rainbow Rascals",
                 "Farm Animals": "Little Lions", "My Family": "Smart Owls", "Friendship & Feelings": "Rainbow Rascals"}[title]],
                 item, qty, due, status, dt(-1, 18) if status == "ready" else None,
                 parents["parent@livekidz.co.za"] if status == "ready" else None),
            )

        # Observations
        obs_specs = [
            ("Amara Khumalo", "Numeracy", "Counts to 20 with one-to-one correspondence", "demonstrated", "Counted 18 blocks without losing track during free play.", "Free play, block corner", "Introduce simple addition with objects.", 12, "released"),
            ("Amara Khumalo", "Language", "Retells a story in sequence", "developing", "Retold The Hungry Caterpillar using the picture cards.", "Story circle", "Invite her to retell a home story.", 5, "released"),
            ("Amara Khumalo", "Social-emotional", "Invites others to join play", "developing", "Invited Zuri to the sandpit and shared the scoop.", "Outdoor play", "Notice and name inclusive moments.", 2, "draft"),
            ("Liam van Wyk", "Motor", "Holds scissors and cuts along a line", "emerging", "Cut along a straight line with hand-over-hand support.", "Creative table", "Offer thinner strips next time.", 8, "released"),
            ("Liam van Wyk", "Language", "Names colours", "developing", "Named red, blue and yellow without prompting.", "Colour hunt", "Play I-spy with colours at home.", 4, "draft"),
            ("Zuri Naidoo", "Social-emotional", "Separates from caregiver with support", "emerging", "Settled after a short cuddle and chose the book corner.", "Morning drop-off", "Keep goodbye routine short and consistent.", 6, "released"),
            ("Naledi Mahlangu", "Language", "Writes own name", "demonstrated", "Wrote her first name independently on her portfolio.", "Portfolio time", "Encourage labelling her drawings.", 10, "released"),
            ("Naledi Mahlangu", "Creative", "Adds detail to drawings", "developing", "Drew a family with faces, fingers and a garden.", "Art table", "Ask her to tell the story of her picture.", 3, "released"),
            ("Noah Botha", "Numeracy", "Matches quantity to numeral", "developing", "Matched 1–5 cards to groups of objects.", "Maths table", "Try 6–10 with a number line.", 7, "draft"),
            ("Imani Jacobs", "Motor", "Builds a tower of 8 blocks", "demonstrated", "Built a tower of 10 blocks and balanced a figure on top.", "Block corner", "Offer wider bases and bridges.", 9, "released"),
            ("Katlego Sithole", "Social-emotional", "Takes turns in a game", "developing", "Waited for his turn in the colour game with one reminder.", "Group game", "Practise turn-taking with a visual timer.", 5, "released"),
            ("Ella Pretorius", "Language", "Recognises all letter sounds", "demonstrated", "Identified 20 letter sounds during the phonics game.", "Literacy table", "Begin blending simple CVC words.", 11, "released"),
            ("Ayanda Nkosi", "Creative", "Plans before creating", "developing", "Told the teacher her plan before starting the collage.", "Art area", "Provide open-ended materials.", 6, "draft"),
            ("Bongani Zulu", "Motor", "Rides a balance bike", "developing", "Steered the balance bike around three cones.", "Outdoor play", "Practise braking on a gentle slope.", 4, "released"),
            ("Thato Molefe", "Numeracy", "Recognises numbers 1–10", "emerging", "Recognised 1–5 and guessed the rest.", "Number train game", "Play number hunt around the room.", 3, "released"),
            ("Lily Adams", "Language", "Uses two-word phrases", "emerging", "Said 'more juice' and 'big dog' during the day.", "Snack time", "Model short phrases and pause for a response.", 7, "released"),
            ("Joshua Mbeki", "Motor", "Pulls to standing", "developing", "Pulled up on the low shelf and cruised two steps.", "Free play", "Offer safe cruising surfaces.", 5, "released"),
            ("Amara Khumalo", "Creative", "Uses colour purposefully", "developing", "Chose warm colours for a sunset and explained why.", "Art table", "Display the work at child height.", 1, "draft"),
        ]
        for name, domain, milestone, level, note, context, next_step, days_ago, status in obs_specs:
            cur.execute(
                "INSERT INTO observation (child_id, teacher_id, domain, milestone, level, note, context, next_step, "
                "observed_on, status, released_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (children[name], teacher1 if name not in ("Zuri Naidoo", "Imani Jacobs", "Joshua Mbeki") else teacher2,
                 domain, milestone, level, note, context, next_step, d(-days_ago), status,
                 dt(-days_ago + 1, 16) if status == "released" else None),
            )

        # Announcements
        anns = [
            ("Spring concert — save the date", "Our Spring Concert is on Friday 11 December at 10:00 in the garden. Each class will share a short song. Families are welcome; please RSVP on the calendar.", None),
            ("Menu update: summer menu", "From Monday we move to the summer menu. Fresh fruit is served at both snacks. Please update allergy information if anything has changed.", None),
            ("Flu season reminder", "Please keep children at home if they have a fever, persistent cough or upset tummy. Thank you for helping keep our little community healthy.", None),
        ]
        for title, body, cls in anns:
            cur.execute("INSERT INTO announcement (centre_id, classroom_id, title, body, created_by) VALUES (?,?,?,?,?)",
                        (centre_id, cls, title, body, admin_id))

        # Threads and messages
        def thread(subject, participants, messages, created_by):
            cur.execute("INSERT INTO message_thread (centre_id, subject, created_by, last_message_at) VALUES (?,?,?,?)",
                        (centre_id, subject, created_by, dt(-1, 16)))
            tid = cur.lastrowid
            for p in participants:
                cur.execute("INSERT INTO thread_participant (thread_id, user_id) VALUES (?,?)", (tid, p))
            for sender, body, offset, hour in messages:
                cur.execute("INSERT INTO message (thread_id, sender_id, body, created_at) VALUES (?,?,?,?)",
                            (tid, sender, body, dt(offset, hour)))
            return tid

        t1 = thread("Amara's reading progress", [parents["parent@livekidz.co.za"], teacher1], [
            (teacher1, "Hi Lerato — Amara retold the whole caterpillar story today, in order, with the picture cards. Such a lovely moment. I have added a note to her portfolio.", -2, 15),
            (parents["parent@livekidz.co.za"], "That is wonderful to hear, thank you Naledi. She has been retelling it at home too — with sound effects for the hungry tummy!", -2, 18),
            (teacher1, "I love that. Would you be happy for us to record a short voice note of her retelling for the portfolio? It stays private to your family.", -1, 9),
            (parents["parent@livekidz.co.za"], "Yes please, that would be lovely. Thank you for asking first.", -1, 12),
        ], teacher1)
        thread("Liam's allergy care plan", [parents["michael@example.com"], teacher1, admin_id], [
            (teacher1, "Hi Michael — just confirming the care plan for Liam. The EpiPen is in the office and his placemat is labelled. We will avoid all nut products at snack time.", -4, 8),
            (parents["michael@example.com"], "Thank you. He had a mild reaction over the weekend to a new granola bar, so we have updated our list at home too.", -4, 10),
            (admin_id, "Thank you for letting us know. I have added the update to his record and will brief the relief staff on Friday.", -3, 8),
        ], teacher1)
        thread("Staff meeting — Friday 15:00", [admin_id, teacher1, teacher2, teacher3], [
            (admin_id, "Reminder: staff meeting Friday at 15:00 in the staff room. Agenda: term reports, the new observation release workflow, and the spring concert.", -2, 9),
            (teacher3, "Thanks Thandi. I will bring the Big Explorers term report drafts.", -1, 14),
        ], admin_id)
        thread("Zuri settling in", [parents["priya@example.com"], teacher2], [
            (teacher2, "Hi Priya — Zuri had a much calmer drop-off today. She settled with the book corner after about five minutes and joined the farm song.", -1, 11),
            (parents["priya@example.com"], "That is a relief, thank you Sipho. She has been talking about the farm song at home.", -1, 13),
        ], teacher2)

        # Events
        event_specs = [
            ("Parent–teacher meetings", "15-minute slots to talk through your child's term. Book at reception or reply here.", dt(5, 14), dt(5, 17), "Rooms 3–5", "parents", 1),
            ("Spring concert", "Each class shares a short song in the garden. Bring a picnic blanket.", dt(12, 10), dt(12, 11, 30), "Garden", "all", 1),
            ("Nutrition workshop", "A practical workshop on packed lunches and fussy eaters, led by our visiting dietitian.", dt(3, 17, 30), dt(3, 19), "Staff room", "parents", 1),
            ("Public holiday — centre closed", "The centre is closed for the public holiday. Emergency care is not available.", dt(17, 0), dt(17, 23, 59), "—", "all", 0),
            ("Sports day", "A morning of obstacle courses, races and cheering. Comfortable shoes please.", dt(55, 9), dt(55, 12), "Rosebank Sports Field", "all", 1),
        ]
        for title, desc, start, end, loc, audience, rsvp in event_specs:
            cur.execute(
                "INSERT INTO event (centre_id, title, description, start_at, end_at, location, audience, requires_rsvp, created_by) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (centre_id, title, desc, start, end, loc, audience, rsvp, admin_id),
            )
            eid = cur.lastrowid
            if rsvp:
                cur.execute("INSERT INTO event_rsvp (event_id, user_id, response) VALUES (?,?,?)", (eid, parents["parent@livekidz.co.za"], "yes"))

        # Incidents
        cur.execute(
            "INSERT INTO incident (child_id, reported_by, day, incident_type, severity, description, action_taken, status, manager_review_at) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (children["Liam van Wyk"], teacher1, d(-3), "Minor injury", "minor",
             "Liam tripped on the grass while running and grazed his knee. Cleaned, dressed and cuddled. He returned to play after ten minutes.",
             "First aid applied; guardian notified at pick-up; incident log completed.", "closed", dt(-3, 15)),
        )
        cur.execute(
            "INSERT INTO incident (child_id, reported_by, day, incident_type, severity, description, action_taken, status) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (children["Imani Jacobs"], teacher2, d(-1), "Allergy check", "minor",
             "A snack contained sesame. It was removed before serving; Imani was not exposed. Menu reviewed with the kitchen.",
             "Snack removed; kitchen briefed; guardian informed.", "open"),
        )

        # Health sessions (illness, allergy, injury, medication)
        health_rows = [
            ("Naledi Mahlangu", "illness", "Fever and sore throat", "Tired, warm to touch, sore throat at morning circle.",
             "moderate", "38.4°C", "Rest in the quiet room; extra fluids; guardian contacted.", "None",
             "open", 1, teacher3, 0, ""),
            ("Zuri Naidoo", "allergy", "Egg exposure check at snack", "No reaction. Egg ingredient spotted on a snack label before serving.",
             "mild", "", "Snack removed; egg-free alternative given; kitchen briefed.", "None",
             "resolved", 1, teacher2, 0, "No reaction observed. Egg-free snacks confirmed for this week."),
            ("Liam van Wyk", "allergy", "Peanut care plan review", "Care plan and adrenaline auto-injector location verified with staff.",
             "moderate", "", "EpiPen confirmed in the office; all staff briefed on the care plan.", "None",
             "monitoring", 1, admin_id, -1, ""),
            ("Imani Jacobs", "illness", "Cough and runny nose", "Mild cough during outdoor play; otherwise happy and eating.",
             "mild", "", "Rest and fluids; guardian informed at pick-up.", "None",
             "resolved", 1, teacher2, -2, "Symptoms cleared after two days at home."),
        ]
        for name, kind, title, symptoms, severity, temp, action, medication, status, notified, recorder, day_offset, resolution in health_rows:
            cur.execute(
                "INSERT INTO health_session (child_id, day, session_type, title, symptoms, severity, temperature, "
                "action_taken, medication, status, guardian_notified, recorded_by, resolution, resolved_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (children[name], d(day_offset), kind, title, symptoms, severity, temp, action, medication,
                 status, notified, recorder, resolution, dt(day_offset, 15) if resolution else None),
            )

        # Pickup people
        for name, people in {
            "Amara Khumalo": [("Lerato Khumalo", "Mother", "+27 82 555 0201", 1), ("Grace Khumalo", "Aunt", "+27 82 555 0401", 1)],
            "Kganya Khumalo": [("Lerato Khumalo", "Mother", "+27 82 555 0201", 1)],
            "Liam van Wyk": [("Michael van Wyk", "Father", "+27 83 555 0202", 1), ("Elsa van Wyk", "Grandmother", "+27 83 555 0402", 1)],
        }.items():
            for pname, rel, phone, auth in people:
                cur.execute("INSERT INTO pickup_person (child_id, name, relationship, phone, is_authorised) VALUES (?,?,?,?,?)",
                            (children[name], pname, rel, phone, auth))

        # Consents
        for name, child_id in children.items():
            for consent_type, granted in [("Media & photos", 1 if name not in ("Liam van Wyk", "Joshua Mbeki") else 0),
                                          ("Excursions", 1), ("Emergency medical care", 1)]:
                cur.execute("INSERT INTO consent (child_id, consent_type, granted, granted_by) VALUES (?,?,?,?)",
                            (child_id, consent_type, granted, parents["parent@livekidz.co.za"]))

        # Absence notice
        cur.execute("INSERT INTO absence_notice (child_id, day, reason, submitted_by) VALUES (?,?,?,?)",
                    (children["Naledi Mahlangu"], date.today().isoformat(), "Fever — staying home today.", parents["themba@example.com"]))

        # Games
        for g in GAMES:
            cur.execute(
                "INSERT INTO game (centre_id, code, title, category, age_min, age_max, objective, mechanics, content_fields, template, emoji, colour, payload) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (centre_id, g["code"], g["title"], g["category"], g["age_min"], g["age_max"], g["objective"],
                 g["mechanics"], g["content_fields"], g["template"], g["emoji"], g["colour"],
                 json.dumps(g["payload"])),
            )

        # Game assignments
        assigns = [
            ("LK-01", classes["Rainbow Rascals"], None, None, "standard", d(3)),
            ("LK-05", classes["Little Lions"], None, None, "standard", d(4)),
            ("LK-17", classes["Smart Owls"], None, None, "standard", d(5)),
            ("LK-08", None, children["Amara Khumalo"], modules["Colours & Shapes"], "challenge", d(2)),
            ("LK-21", None, children["Liam van Wyk"], None, "standard", d(6)),
            ("LK-14", None, children["Imani Jacobs"], None, "standard", d(7)),
        ]
        for code, cls, child, module, difficulty, due in assigns:
            gid = cur.execute("SELECT id FROM game WHERE code=?", (code,)).fetchone()[0]
            cur.execute(
                "INSERT INTO game_assignment (game_id, classroom_id, child_id, module_id, difficulty, due_at, assigned_by) "
                "VALUES (?,?,?,?,?,?,?)",
                (gid, cls, child, module, difficulty, due, teacher1),
            )

        # Game sessions
        for i, (name, code, score, total) in enumerate([
            ("Amara Khumalo", "LK-08", 3, 3), ("Amara Khumalo", "LK-01", 2, 3),
            ("Liam van Wyk", "LK-05", 2, 3), ("Liam van Wyk", "LK-21", 3, 3),
            ("Zuri Naidoo", "LK-05", 3, 3), ("Noah Botha", "LK-17", 2, 2),
            ("Imani Jacobs", "LK-14", 1, 1), ("Ella Pretorius", "LK-06", 3, 3),
        ]):
            gid = cur.execute("SELECT id FROM game WHERE code=?", (code,)).fetchone()[0]
            cur.execute(
                "INSERT INTO game_session (child_id, game_id, started_at, completed_at, score, total) VALUES (?,?,?,?,?,?)",
                (children[name], gid, dt(-i - 1, 10), dt(-i - 1, 10, 12), score, total),
            )

        # Notifications
        notify_specs = [
            (parents["parent@livekidz.co.za"], "New observation for Amara", "Counts to 20 with one-to-one correspondence", "/children", "learning"),
            (parents["parent@livekidz.co.za"], "New module: Colours & Shapes", "A new learning module has been published for Rainbow Rascals.", "/learning", "learning"),
            (parents["parent@livekidz.co.za"], "Invoice due", "November care invoice is due on the 7th.", "/fees", "finance"),
            (teacher1, "Observation awaiting release", "3 drafts are waiting for review.", "/observations", "info"),
            (teacher1, "New message from Lerato Khumalo", "Thank you for asking first.", "/messages", "message"),
            (admin_id, "Overdue fees", "4 invoices are overdue.", "/admin/finance", "finance"),
            (parents["michael@example.com"], "Incident report available", "Please review and acknowledge Liam's incident report.", "/more", "info"),
            (parents["themba@example.com"], "Health update for Naledi", "Fever and sore throat recorded today. Rest and fluids provided.", "/my-health", "health"),
            (parents["priya@example.com"], "Health update for Zuri", "Egg-free snack confirmed after a label check. No reaction observed.", "/my-health", "health"),
        ]
        for uid, title, body, link, kind in notify_specs:
            cur.execute("INSERT INTO notification (user_id, title, body, link, kind) VALUES (?,?,?,?,?)",
                        (uid, title, body, link, kind))

        # Audit trail
        for action, entity, detail in [
            ("seeded centre", "centre", "Little Stars Crèche"),
            ("published module", "module", "Colours & Shapes"),
            ("released observation", "observation", "Amara Khumalo · Numeracy"),
            ("recorded payment", "invoice", "October care invoices"),
            ("assigned game", "game", "LK-08 → Amara Khumalo"),
            ("logged health session", "child", "Naledi Mahlangu · Fever and sore throat"),
        ]:
            cur.execute("INSERT INTO audit_event (tenant_id, actor_id, action, entity, detail) VALUES (?,?,?,?,?)",
                        (tenant_id, admin_id, action, entity, detail))

        db.commit()
        print(f"Seeded {DB_PATH}")
        print(f"Starter password for every account: {STARTER_PASSWORD}")


if __name__ == "__main__":
    main()
