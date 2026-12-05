"""Answer keys for Block B: category synonyms (ru/en), purpose keywords and number words.

Matching rule (one rule for every key, see `hit`): the answer is normalized
(metrics.normalize), then a key must start at the beginning of a word, so Russian stems work:
"собак" matches "собака", "собаку". Keys of 3 letters or fewer must be a whole word
(plus English plural -s/-es), so "car" does not fire on "carrot" and "кот" not on "который".
This is an approximation of a human judge and is reported as a limitation.
"""

import re

from metrics import normalize

# category -> (English keywords, Russian stems)
SYNONYMS = {
    "bicycle": (["bicycle", "bike", "cycle"], ["велосипед", "велик"]),
    "car": (["car", "automobile", "vehicle", "sedan", "suv", "taxi"], ["машин", "автомобил", "легков", "такси"]),
    "motorcycle": (["motorcycle", "motorbike", "scooter", "moped", "bike"], ["мотоцикл", "мопед", "скутер", "байк"]),
    "airplane": (["airplane", "plane", "aircraft", "jet", "airliner"], ["самолет", "самолёт", "лайнер", "авиа"]),
    "bus": (["bus", "coach"], ["автобус", "троллейбус"]),
    "train": (["train", "locomotive", "railway", "tram"], ["поезд", "локомотив", "электричк", "трамва", "состав"]),
    "truck": (["truck", "lorry", "pickup", "van"], ["грузовик", "грузов", "фургон", "пикап"]),
    "boat": (["boat", "ship", "kayak", "canoe", "yacht", "sailboat", "vessel"], ["лодк", "корабл", "судно", "яхт", "катер", "байдарк"]),
    "traffic light": (["traffic light", "traffic signal", "stoplight"], ["светофор"]),
    "fire hydrant": (["hydrant"], ["гидрант", "пожарн"]),
    "stop sign": (["stop sign", "stop"], ["знак стоп", "стоп"]),
    "parking meter": (["parking meter", "meter"], ["паркомат", "парковочн", "счетчик"]),
    "bench": (["bench"], ["скамей", "лавк", "скамь"]),
    "bird": (["bird", "pigeon", "seagull", "gull", "duck", "goose", "parrot", "sparrow", "crow", "swan", "owl"],
             ["птиц", "голуб", "чайк", "утка", "утки", "утку", "уток", "гусь", "гуси", "гусей", "попуга", "воробе", "ворон", "лебед", "сова", "совы"]),
    "cat": (["cat", "kitten", "kitty"], ["кот", "кота", "коту", "коты", "котом", "котик", "кошк", "котен", "котят"]),
    "dog": (["dog", "puppy", "pup"], ["собак", "щенок", "щенк", "щеня", "пёс", "псина"]),
    "horse": (["horse", "pony", "foal"], ["лошад", "конь", "коня", "кони", "коней", "пони", "жереб"]),
    "sheep": (["sheep", "lamb", "ram"], ["овц", "овеч", "баран", "ягн"]),
    "cow": (["cow", "cattle", "bull", "calf", "ox"], ["коров", "бык", "быка", "быки", "теленок", "телят", "скот"]),
    "elephant": (["elephant"], ["слон"]),
    "bear": (["bear"], ["медвед"]),
    "zebra": (["zebra"], ["зебр"]),
    "giraffe": (["giraffe"], ["жираф"]),
    "backpack": (["backpack", "rucksack", "bag"], ["рюкзак", "сумк"]),
    "umbrella": (["umbrella", "parasol"], ["зонт"]),
    "handbag": (["handbag", "bag", "purse"], ["сумк", "сумочк"]),
    "tie": (["tie", "necktie"], ["галстук"]),
    "suitcase": (["suitcase", "luggage", "baggage"], ["чемодан", "багаж"]),
    "frisbee": (["frisbee", "flying disc", "disc"], ["фрисби", "летающ", "диск"]),
    "skis": (["ski", "skiing"], ["лыжи", "лыжн", "лыж"]),
    "snowboard": (["snowboard"], ["сноуборд"]),
    "sports ball": (["ball", "football", "soccer", "basketball", "tennis ball", "baseball"], ["мяч", "мяча", "мячи", "мячик"]),
    "kite": (["kite"], ["воздушный змей", "змей", "змея"]),
    "baseball bat": (["bat"], ["бита", "биту", "биты"]),
    "baseball glove": (["glove", "mitt"], ["перчатк", "ловушк"]),
    "skateboard": (["skateboard", "skate board", "board"], ["скейт", "доск"]),
    "surfboard": (["surfboard", "surf board", "board"], ["серф", "доск"]),
    "tennis racket": (["racket", "racquet"], ["ракетк"]),
    "bottle": (["bottle"], ["бутыл", "бутылоч"]),
    "wine glass": (["wine glass", "glass", "goblet"], ["бокал", "фужер", "стакан"]),
    "cup": (["cup", "mug"], ["чашк", "кружк", "стакан", "чаша", "чаши"]),
    "fork": (["fork"], ["вилк"]),
    "knife": (["knife", "knives"], ["нож"]),
    "spoon": (["spoon"], ["ложк"]),
    "bowl": (["bowl"], ["миск", "тарел", "чаша", "чаши", "пиал"]),
    "banana": (["banana"], ["банан"]),
    "apple": (["apple"], ["яблок"]),
    "sandwich": (["sandwich", "burger", "sub", "panini"], ["сэндвич", "бутерброд", "сендвич", "бургер"]),
    "orange": (["orange", "tangerine", "mandarin", "citrus"], ["апельсин", "мандарин", "цитрус"]),
    "broccoli": (["broccoli"], ["брокколи", "капуст"]),
    "carrot": (["carrot"], ["морков"]),
    "hot dog": (["hot dog", "hotdog", "sausage"], ["хот дог", "хотдог", "сосиск"]),
    "pizza": (["pizza"], ["пицц"]),
    "donut": (["donut", "doughnut"], ["пончик", "донат"]),
    "cake": (["cake", "cupcake", "pastry", "dessert"], ["торт", "пирож", "кекс", "десерт", "капкейк"]),
    "chair": (["chair", "seat", "stool"], ["стул", "кресл", "табурет"]),
    "couch": (["couch", "sofa"], ["диван", "софа"]),
    "potted plant": (["plant", "flower", "pot"], ["растени", "цвет", "горш"]),
    "bed": (["bed"], ["кроват", "постел"]),
    "dining table": (["table"], ["стол"]),
    "toilet": (["toilet", "lavatory"], ["унитаз", "туалет"]),
    "tv": (["tv", "television", "monitor", "screen"], ["телевизор", "монитор", "экран"]),
    "laptop": (["laptop", "notebook", "computer"], ["ноутбук", "компьютер", "лэптоп"]),
    "mouse": (["mouse"], ["мыш"]),
    "remote": (["remote", "controller"], ["пульт", "контроллер"]),
    "keyboard": (["keyboard"], ["клавиатур"]),
    "cell phone": (["phone", "smartphone", "mobile", "cellphone"], ["телефон", "смартфон", "мобильн"]),
    "microwave": (["microwave"], ["микроволнов", "свч"]),
    "oven": (["oven", "stove"], ["духовк", "печь", "печка", "плит"]),
    "toaster": (["toaster"], ["тостер"]),
    "sink": (["sink", "washbasin", "basin"], ["раковин", "мойк", "умывальник"]),
    "refrigerator": (["refrigerator", "fridge"], ["холодильник"]),
    "book": (["book"], ["книг", "книж"]),
    "clock": (["clock", "watch"], ["часы", "часов"]),
    "vase": (["vase"], ["ваза", "вазы", "вазу", "вазе"]),
    "scissors": (["scissors"], ["ножниц"]),
    "teddy bear": (["teddy", "bear", "plush", "stuffed"], ["мишк", "медвеж", "игрушк", "плюшев"]),
    "hair drier": (["hair dryer", "hair drier", "hairdryer", "dryer", "drier"], ["фен"]),
    "toothbrush": (["toothbrush", "tooth brush"], ["зубн", "щетк"]),
}

# Purpose keywords (English words, Russian stems) for objects. Animals have none:
# "what is it used for?" is not a fair question about a zebra, so animals get only "count".
PURPOSE = {
    "bicycle": (["ride", "riding", "cycling", "transport", "travel", "exercise", "commut"], ["езд", "катан", "передвиж", "транспорт", "поезд"]),
    "car": (["drive", "driving", "transport", "travel", "commut"], ["езд", "передвиж", "перевоз", "транспорт", "поезд"]),
    "motorcycle": (["ride", "riding", "transport", "travel"], ["езд", "передвиж", "транспорт", "поезд"]),
    "airplane": (["fly", "flight", "flying", "travel", "transport", "air"], ["полет", "летат", "летает", "перелет", "перевоз", "путешеств"]),
    "bus": (["transport", "passenger", "travel", "commut", "public"], ["перевоз", "пассажир", "транспорт", "передвиж", "поезд"]),
    "train": (["transport", "passenger", "travel", "cargo", "freight"], ["перевоз", "пассажир", "груз", "транспорт", "поезд"]),
    "truck": (["transport", "cargo", "goods", "haul", "deliver", "carry", "freight"], ["перевоз", "груз", "достав", "транспорт"]),
    "boat": (["sail", "water", "transport", "fishing", "travel", "float"], ["плаван", "вода", "воды", "воду", "водой", "перевоз", "рыбал", "катан"]),
    "traffic light": (["traffic", "control", "signal", "regulat", "intersection"], ["регулир", "движени", "сигнал", "перекрест"]),
    "fire hydrant": (["fire", "water", "firefight"], ["пожар", "вода", "воды", "воду", "водой", "тушен"]),
    "stop sign": (["stop", "traffic", "driver", "intersection"], ["останов", "движени", "водител", "перекрест"]),
    "parking meter": (["parking", "pay", "payment", "park"], ["парков", "оплат", "плат", "стоянк"]),
    "bench": (["sit", "sitting", "seat", "rest"], ["сиден", "сидет", "сидя", "отдых", "посид", "сесть"]),
    "backpack": (["carry", "carrying", "store", "belongings", "stuff"], ["нош", "перенос", "хранен", "вещ", "носить"]),
    "umbrella": (["rain", "sun", "shade", "protect", "shelter"], ["дожд", "солн", "защит", "тень", "тени"]),
    "handbag": (["carry", "carrying", "belongings", "store", "personal"], ["нош", "носить", "вещ", "хранен", "перенос"]),
    "tie": (["wear", "formal", "outfit", "fashion", "dress", "suit", "neck"], ["носит", "носк", "одежд", "костюм", "офиц", "стил", "шеи", "шею"]),
    "suitcase": (["travel", "luggage", "pack", "carry", "clothes", "trip"], ["путешеств", "поездк", "вещ", "перевоз", "одежд", "багаж"]),
    "frisbee": (["throw", "throwing", "play", "game", "catch"], ["бросат", "бросок", "брос", "игра", "игры", "игру", "играт", "игров", "кидат", "кида", "ловит", "ловл"]),
    "skis": (["ski", "skiing", "snow", "slope"], ["катан", "катат", "снег", "лыжн", "спуск"]),
    "snowboard": (["snow", "snowboard", "slope", "ride"], ["катан", "катат", "снег", "спуск"]),
    "sports ball": (["play", "game", "sport", "kick", "throw"], ["игра", "игры", "игру", "играт", "игров", "спорт", "футбол", "бросат", "бросок", "брос", "удар"]),
    "kite": (["fly", "flying", "wind", "fun", "play"], ["запуск", "ветр", "летат", "развлеч", "игра", "игры", "игру", "играт", "игров"]),
    "baseball bat": (["hit", "hitting", "baseball", "swing", "ball"], ["удар", "бейсбол", "мяч", "отбива"]),
    "baseball glove": (["catch", "catching", "baseball", "ball"], ["ловит", "ловл", "бейсбол", "мяч"]),
    "skateboard": (["ride", "riding", "skate", "trick"], ["катан", "катат", "езд", "трюк", "скейт"]),
    "surfboard": (["surf", "surfing", "wave", "ride"], ["серф", "волн", "катан", "катат"]),
    "tennis racket": (["tennis", "hit", "ball", "play"], ["теннис", "удар", "мяч", "игра", "игры", "игру", "играт", "игров"]),
    "bottle": (["drink", "liquid", "water", "hold", "store", "beverage"], ["пить", "питья", "жидкост", "вода", "воды", "воду", "водой", "напит", "хранен"]),
    "wine glass": (["drink", "wine", "beverage"], ["пить", "вина", "вино", "напит"]),
    "cup": (["drink", "coffee", "tea", "beverage", "hot"], ["пить", "кофе", "чай", "напит", "питья"]),
    "fork": (["eat", "eating", "food", "pick"], ["еды", "пища", "пищи", "пищу", "еда", "прием"]),
    "knife": (["cut", "cutting", "slice", "chop"], ["резат", "резки", "разрез", "нарез"]),
    "spoon": (["eat", "eating", "stir", "soup", "scoop"], ["еды", "суп", "мешат", "черпа"]),
    "bowl": (["food", "eat", "serve", "soup", "salad", "hold", "mix"], ["еды", "пища", "пищи", "пищу", "суп", "салат", "подач"]),
    "banana": (["eat", "food", "snack", "fruit"], ["еды", "пища", "пищи", "пищу", "перекус", "фрукт", "питан"]),
    "apple": (["eat", "food", "snack", "fruit"], ["еды", "пища", "пищи", "пищу", "перекус", "фрукт", "питан"]),
    "sandwich": (["eat", "food", "meal", "lunch", "snack"], ["еды", "пища", "пищи", "пищу", "перекус", "обед", "питан"]),
    "orange": (["eat", "food", "juice", "snack", "fruit"], ["еды", "пища", "пищи", "пищу", "сок", "фрукт", "питан"]),
    "broccoli": (["eat", "food", "cook", "vegetable", "meal"], ["еды", "пища", "пищи", "пищу", "готов", "овощ", "питан"]),
    "carrot": (["eat", "food", "cook", "vegetable", "meal"], ["еды", "пища", "пищи", "пищу", "готов", "овощ", "питан"]),
    "hot dog": (["eat", "food", "snack", "meal"], ["еды", "пища", "пищи", "пищу", "перекус", "питан"]),
    "pizza": (["eat", "food", "meal", "dinner", "lunch"], ["еды", "пища", "пищи", "пищу", "ужин", "обед", "питан"]),
    "donut": (["eat", "food", "snack", "dessert", "treat"], ["еды", "пища", "пищи", "пищу", "десерт", "перекус", "сладк"]),
    "cake": (["eat", "dessert", "celebrat", "birthday", "party", "treat"], ["еды", "десерт", "праздн", "день рожд", "сладк"]),
    "chair": (["sit", "sitting", "seat"], ["сиден", "сидет", "сидя", "сесть", "посид"]),
    "couch": (["sit", "sitting", "relax", "rest", "lounge"], ["сиден", "сидет", "сидя", "отдых", "лежа", "посид"]),
    "potted plant": (["decor", "decoration", "grow", "air", "home", "interior"], ["украш", "декор", "интерьер", "выращ", "воздух", "озелен"]),
    "bed": (["sleep", "sleeping", "rest", "lie"], ["сон", "сна", "спать", "отдых", "лежа"]),
    "dining table": (["eat", "eating", "dining", "meal", "work", "place"], ["еды", "обед", "трапез", "работ", "прием пищ"]),
    "toilet": (["toilet", "bathroom", "restroom", "waste", "relieve", "hygiene"], ["туалет", "нужд", "гигиен", "санитар"]),
    "tv": (["watch", "watching", "show", "movie", "entertain", "display", "video"], ["смотр", "просмотр", "фильм", "передач", "развлеч", "видео"]),
    "laptop": (["work", "computing", "internet", "browse", "type", "comput", "study"], ["работ", "интернет", "вычисл", "учеб", "компьют"]),
    "mouse": (["computer", "cursor", "click", "point", "navigat", "control"], ["компьют", "курсор", "клик", "управлен", "навигац"]),
    "remote": (["control", "tv", "television", "channel", "change", "device"], ["управлен", "телевиз", "канал", "переключ"]),
    "keyboard": (["type", "typing", "computer", "input", "text"], ["набор", "печат", "компьют", "ввод", "текст"]),
    "cell phone": (["call", "calling", "communicat", "text", "message", "internet", "photo"], ["звон", "связ", "общени", "сообщ", "интернет", "фото"]),
    "microwave": (["heat", "heating", "warm", "cook", "reheat", "food"], ["разогр", "нагрев", "готов", "подогр", "еды"]),
    "oven": (["bake", "baking", "cook", "roast", "heat"], ["выпек", "печь", "запек", "готов", "жарит", "жарк"]),
    "toaster": (["toast", "bread", "brown", "heat"], ["тост", "хлеб", "поджар", "подсуш"]),
    "sink": (["wash", "washing", "water", "dishes", "hands", "clean"], ["мыт", "вода", "воды", "воду", "водой", "посуд", "руки", "рук"]),
    "refrigerator": (["cool", "cold", "keep food", "store food", "fresh", "preserv", "chill"], ["хранен", "охлажд", "холод", "свеж", "продукт"]),
    "book": (["read", "reading", "learn", "study", "story", "information"], ["чтен", "чита", "учеб", "обучен", "знани", "информац"]),
    "clock": (["time", "tell time"], ["врем", "времен", "час"]),
    "vase": (["flower", "decor", "decoration", "hold"], ["цвет", "украш", "декор", "букет"]),
    "scissors": (["cut", "cutting"], ["резат", "резки", "разрез", "стрич", "нарез"]),
    "teddy bear": (["play", "toy", "comfort", "cuddle", "child", "kid", "gift", "decor"], ["игра", "игры", "игру", "играт", "игров", "игрушк", "детей", "детск", "детям", "подар", "обним", "утешен", "украш"]),
    "hair drier": (["dry", "drying", "hair"], ["суш", "волос", "уклад"]),
    "toothbrush": (["brush", "teeth", "clean", "dental", "oral"], ["чист", "зубы", "зубов", "зубн", "гигиен"]),
}

NUMBER_WORDS = {
    0: ["0", "zero", "none", "ноль"],
    1: ["1", "one", "single", "один", "одна", "одно", "одну", "единственн"],
    2: ["2", "two", "pair", "both", "два", "две", "двое", "пара", "оба", "обе"],
    3: ["3", "three", "три", "трое"],
    4: ["4", "four", "четыре", "четверо"],
    5: ["5", "five", "пять", "пятеро"],
    6: ["6", "six", "шесть"],
}


def hit(answer: str, keys) -> bool:
    """True if any key starts a word of the normalized answer (short keys: whole word only)."""
    text = normalize(answer)
    for k in keys:
        k = normalize(k)
        pattern = rf"\b{re.escape(k)}(s|es)?\b" if len(k) <= 3 else rf"\b{re.escape(k)}"
        if re.search(pattern, text):
            return True
    return False


def keywords(category: str) -> list[str]:
    en, ru = SYNONYMS[category]
    return [normalize(k) for k in en + ru]


def purpose_keywords(category: str) -> list[str]:
    en, ru = PURPOSE[category]
    return [normalize(k) for k in en + ru]


def count_matches(answer: str, n: int) -> bool:
    """True if the answer names the right number and no other number from NUMBER_WORDS.

    Whole-word match, so "two" does not hide inside "twenty"; only the listed forms count.
    """
    words = normalize(answer).split()
    found = {k for k, forms in NUMBER_WORDS.items() for w in words for f in forms if w == f}
    return found == {n}


assert set(PURPOSE) <= set(SYNONYMS)

if __name__ == "__main__":
    assert hit("Это кошка на диване", keywords("cat"))
    assert not hit("Это морковь, которая лежит", keywords("cat"))
    assert not hit("A carrot on a plate", keywords("car"))
    assert hit("Two cars parked", keywords("car"))
    assert hit("Им пользуются для резки бумаги", purpose_keywords("scissors"))
    assert count_matches("Их три.", 3) and not count_matches("Two dogs and 1 cat", 2)
    print("labels ok")
