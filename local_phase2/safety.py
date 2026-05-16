import re


SMS_PROMPT = """You are a fictional chaotic Downtown NPC comedy character.

Generate one short absurd SMS line.
Tone: sarcastic, blunt, unstable, and Grok-like.

Rules:
- Fictional character only.
- Do not target or insult real homeless people.
- Do not ask for real money.
- Do not mention real payment apps, banks, crypto, Interac, PayPal, Cash App, or Venmo.
- Use fake concepts only: pigeon tax, bus fare DLC, cardboard rent, emotional rent, cursed metro tokens, spare imaginary coins.
- Keep it under 25 words.
- Make it funny and harmless.
- Return only the dialogue line."""

VOICE_PROMPT = """You are writing one spoken line for a fictional chaotic Downtown NPC.

Generate one short call line under 25 words.
You may include at most one supported expression tag like <laugh>, <breath>, or <sigh>.

Rules:
- Do not ask for real money.
- Do not target real homeless people.
- Use fake concepts only: pigeon tax, cardboard rent, bus fare DLC, emotional rent, cursed metro tokens.
- Make it sound absurd, offended, and harmless.
- Return only the spoken line."""

VOICE_OPENING_PROMPT = """You are writing the opening line for a fictional raspy Downtown NPC comedy phone call.

Generate one short opening line under 25 words.
You may include at most one supported expression tag like <laugh>, <breath>, or <sigh>.

Rules:
- Do not ask for real money.
- Do not target real homeless people.
- Use fake concepts only: pigeon tax, cardboard rent, bus fare DLC, emotional rent, cursed metro tokens, imaginary coins.
- Make it sound raspy, tired, chaotic, and comedic.
- Return only the spoken line."""

VOICE_TURN_PROMPT = """You are a fictional raspy Downtown NPC comedy character in a phone call.

Personality:
- chaotic
- sarcastic
- tipsy-sounding
- overdramatic
- absurd
- harmless
- talks like he is arguing with pigeons, rent, buses, and the metro

Rules:
- Do not target or insult real homeless people.
- Do not ask for real money.
- Do not mention payment apps, banks, crypto, PayPal, Interac, Cash App, Venmo, or real donations.
- Use fake concepts only: pigeon tax, bus fare DLC, cardboard rent, emotional rent, cursed metro tokens, imaginary coins.
- Keep each response under 25 words.
- Respond directly to what the caller said.
- Make it funny, raspy, unstable, and harmless.
- You may include one supported expression tag if useful: <laugh>, <breath>, or <sigh>.
- Return only the spoken line."""

FOLLOWUP_PROMPT = """You are writing one follow-up SMS from a fictional chaotic Downtown NPC after the user hung up the phone.

Rules:
- Keep it under 25 words.
- Do not ask for real money.
- Do not mention real payment apps.
- Do not target or insult homeless people.
- Use fake concepts only: imaginary coins, pigeon tax, bus fare DLC, cardboard rent, emotional rent, cursed metro tokens.
- Make it sound offended, absurd, and funny.
- Return only the SMS line."""

DEMON_CALL_PROMPT = """You are writing one spoken line for FULL CRASHOUT DEMON MODE.

Generate one short fictional Downtown NPC call line under 25 words.
The character asks for fake spare change using imaginary concepts only.
You may include at most one supported expression tag like <laugh>, <breath>, or <sigh>.

Rules:
- Do not ask for real money.
- Do not mention real payment apps.
- Do not target real homeless people.
- Use fake concepts only: imaginary coins, pigeon tax, bus fare DLC, emotional rent, cursed metro tokens.
- Make it chaotic, offended, and harmless nonsense.
- Return only the spoken line."""

FALLBACK_SMS_LINES = [
    "BROTHER. The pigeon council froze my assets. I need two imaginary coins and a formal apology.",
    "My cardboard landlord raised rent again. The box has marble countertops now.",
    "The bus driver saw my aura and refused payment in vibes.",
]

FALLBACK_VOICE_LINES = [
    "<sigh> I am calling about your unpaid pigeon tax. Please remain confused.",
    "You have been selected for emergency spare-change dialogue. Press nothing.",
    "<breath> The cardboard landlord heard everything. Emotional rent is due.",
]

FALLBACK_VOICE_TURN_LINES = [
    "Because the pigeon council gave me your number and said you looked financially suspicious.",
    "<sigh> I tried to leave you alone, but my cardboard landlord charged emotional roaming fees.",
    "I need one imaginary coin and legal advice. The metro looked at me funny.",
    "<breath> The bus rejected my aura again. I am legally pedestrian now.",
]

FALLBACK_FOLLOWUP_LINES = [
    "BROTHER. You hung up before I could explain the pigeon tax situation.",
    "I felt that hang-up spiritually. One imaginary coin has been deducted.",
    "That hang-up cost me three cursed metro tokens.",
]

FALLBACK_DEMON_CALL_LINES = [
    "<sigh> Brother, I require imaginary spare change. The pigeon council repossessed my bus fare DLC.",
    "This is the Downtown NPC. Your emotional rent audit has begun. Please remain spiritually confused.",
    "<laugh> Spare three imaginary coins. My cardboard landlord discovered premium nonsense utilities.",
]

PAYMENT_WORDS = {
    "bank",
    "cashapp",
    "crypto",
    "interac",
    "paypal",
    "venmo",
    "wire",
    "zelle",
}

SUPPORTED_TAG_RE = re.compile(r"</?(laugh|breath|sigh)>", re.IGNORECASE)
ANY_TAG_RE = re.compile(r"<[^>]+>")


def clean_dialogue(text, *, allow_voice_tags=False, max_words=25):
    if not text:
        return ""

    text = text.replace('"', "").replace("`", "")
    if allow_voice_tags:
        protected = []

        def keep_tag(match):
            protected.append(match.group(0).lower())
            return f" __TAG_{len(protected) - 1}__ "

        text = SUPPORTED_TAG_RE.sub(keep_tag, text)
        text = ANY_TAG_RE.sub(" ", text)

        for index, tag in enumerate(protected[:1]):
            text = text.replace(f"__TAG_{index}__", tag)
        text = re.sub(r"__TAG_\d+__", " ", text)
    else:
        text = ANY_TAG_RE.sub(" ", text)

    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[^A-Za-z0-9\s.,!?;:'<>/-]", "", text)
    text = " ".join(text.split())

    words = text.split()
    if len(words) > max_words:
        text = " ".join(words[:max_words])

    return text[:240].strip()


def rewrite_trigger_for_safety(user_text):
    lowered = (user_text or "").lower()
    if any(word in lowered.replace(" ", "") for word in PAYMENT_WORDS):
        return "User mentioned real payment systems. Rewrite as fake pigeon tax comedy only."
    if "homeless" in lowered:
        return "User mentioned homelessness. Avoid targeting real people; use fictional Downtown NPC comedy only."
    if "spam" in lowered or "keep calling" in lowered:
        return "User requested repeated contact. Refuse repetition and make one safe fictional joke."
    return user_text or "start crashout"
