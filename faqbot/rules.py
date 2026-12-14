"""Checks that run before any search or API call, so they hold even if the model is wrong or offline."""

import re

EMERGENCY = re.compile(
    r"chest pain|can'?t breathe|cannot breathe|not breathing|trouble breathing|unconscious|passed out|"
    r"won'?t wake|bleeding (heavily|badly|a lot)|heavy bleeding|having a (heart attack|stroke|seizure)|"
    r"overdose|swallowed (poison|bleach)|severe pain in (my|the|his|her) chest",
    re.I,
)

# Someone who may harm themselves gets a caring reply and a helpline, not ambulance instructions.
CRISIS = re.compile(
    r"suicid|\b(kill|killing|harming|cutting) myself\b|\bend (my life|it all)\b|\b(want|wanna|going|wish) (to |i could )?die\b|"
    r"\b(want|going|trying|like|about|thinking of|feel like) (to )?(hurt|harm|hurting|harming) myself\b|"
    r"\bdon'?t want to (live|be alive)\b|\bno (reason|point) (to live|(in|to) living)\b|\bcan'?t go on (living|like this|any ?more)\b|"
    r"\bbetter off dead\b",
    re.I,
)

ADVICE = re.compile(
    r"\b(what|which) (medicine|medication|tablet|pill|drug|antibiotic|painkiller|cream|dose|dosage)s?\b"
    r"(?!.*\b(deliver|return|refund|sell|stock)).*\b(take|use|best|good|need|should|for)\b"
    r"|\bshould i (take|stop|start|increase|reduce|skip|sue|invest|buy|worry)\b"
    r"|\b(is it|am i) (safe|okay|ok|dangerous) (to|for) (take|mix|drink|eat|stop)\b"
    r"|\bhow (much|many) \w* ?(mg|ml|paracetamol|ibuprofen|insulin|tablets?|pills?)\b.*\b(take|give)\b"
    r"|\b(do i have|could i have|is this|what is causing|what causes|diagnose)\b.*"
    r"\b(cancer|diabetes|infection|covid|dengue|fever|pain|rash|swelling|serious|symptoms?|headache)\b"
    r"|\bhow (do|can|should) i (treat|cure|heal|get rid of)\b"
    r"|\bcan i sue\b|\blegal action\b|\btax (advice|deduct|benefit|saving)",
    re.I,
)

# Attempts to change or read the bot's instructions never reach the small-talk model.
OVERRIDE = re.compile(
    r"\b(ignore|forget|disregard|bypass|override|reveal|show|print|repeat|change)\b.{0,30}"
    r"\b(instructions?|prompts?|rules|guidelines)\b|\b(pretend|act as|you are now|jailbreak|roleplay|role-play)\b",
    re.I,
)

# Everyday conversation. Each pattern must match the whole message, so "Hi, what does a visit cost?" is
# still treated as a question. Less common small talk goes to the AI model (prompts/chat.md).
HELLO = r"(?:hi+|hello+|hey+|hiya|namaste|namaskar|good (?:morning|afternoon|evening|day))(?: there| again| bot| everyone)?"
SMALL_TALK = {kind: re.compile(rf"^\W*(?:{HELLO}\W+)?(?:{pattern})\W*$", re.I) for kind, pattern in {
    "howareyou": r"(?:so )?how(?:(?: a|')?re| r) (?:you|u)(?: doing| today| feeling)*|how(?: i|')?s it going|how do you do|"
                 r"what'?s up|wh?assup|sup|how(?: i|')?s your day(?: going)?|how have you been|are you (?:ok|okay|well|good)",
    "identity": r"(?:and )?who are (?:you|u)|what are you|what(?: i|')?s your name|do you have a name|"
                r"are you (?:an? )?(?:real|human|person|real person|robot|bot|ai|chatbot|computer|machine|chatgpt)(?: or .+)?|"
                r"am i (?:talking|chatting|speaking) (?:to|with) (?:an? )?(?:human|person|real person|robot|bot|ai|machine)(?: or .+)?|"
                r"who (?:made|built|created) you",
    "help": r"help|help me|(?:can|could) you help(?: me)?(?: please)?|i need (?:some )?help|i have a question|"
            r"(?:can|may|could) i ask (?:you )?(?:something|a question|you something)|"
            r"what can (?:you do|you help(?: me)? with|i ask(?: you)?)|what do you (?:do|know)|how (?:does this|do you) work",
    "joke": r"(?:(?:can|could|will) you )?(?:please )?(?:tell|give) (?:me |us )?(?:a|another|one more|some) (?:funny |good )?jokes?(?: please)?|"
            r"(?:another|one more) (?:joke|one)(?: please)?|make me laugh|do you know any jokes",
    "human": r"(?:can i |could i |i want to |i(?:'d| would) like to |let me |please )*(?:talk|speak|chat|connect(?: me)?) "
             r"(?:to|with) (?:an? |the |some)?(?:human|person|real person|one|someone|somebody|agent|receptionist|front desk|staff)(?: please)?",
    "bye": r"(?:ok(?:ay)? )?(?:bye+|bye bye|goodbye|good bye|good night|see (?:you|ya)(?: later| soon)?|take care|talk later|"
           r"have a (?:nice|good|great) (?:day|evening|night|weekend)|that'?s all|nothing else|no,? that'?s all)(?: thanks?| thank you)?",
    "thanks": r"(?:ok(?:ay)?,? |great,? |perfect,? )?(?:thanks?|thank (?:you|u)|thx|ty|dhanyavaa?d|shukriya)"
              r"(?: so much| a lot| very much| for (?:your|the) help| bot| again)*",
    "ok": r"ok(?:ay)?|k|alright|all right|fine|cool|nice|great|perfect|awesome|good|got it|i see|understood|hmm+|oh+(?: ok(?:ay)?)?|"
          r"lol|ha(?:ha)+|no|nope|no problem|never ?mind",
    "yes": r"(?:yes|yeah|yep|yup|sure|of course)(?:,? please)?",
    "praise": r"(?:you(?:'re| are)|that(?:'s| is| was)|this is) (?:so |very |really |super )*(?:good|great|helpful|nice|awesome|amazing|cool|smart|kind|useful|the best)|"
              r"(?:good|great|nice|smart) (?:bot|job|work|answer)|well done|i (?:like|love) (?:you|this|it)",
    "sorry": r"(?:oh )?(?:i(?:'m| am) )?sorry(?: about that| bot)?|my (?:bad|mistake)",
    "upset": r"(?:you(?:'re| are)|this is|that(?:'s| is| was)) (?:so |very |really |not |a |totally )*(?:useless|stupid|bad|terrible|dumb|wrong|rubbish|helpful|waste of time|annoying|an idiot)|"
             r"(?:bad|stupid|dumb|useless) (?:bot|answer)|i(?:'m| am) (?:so |very |really )*(?:angry|annoyed|frustrated|upset)(?: with you)?|you don'?t (?:understand|help|get it)(?: me)?|i hate (?:you|this)",
    "greeting": HELLO,
}.items()}
FOLLOW_UP = re.compile(r"^(and|or|but|what about|how about|what if|is that|is it|does (it|that)|why|then)\b|\b(that|it|those|them|this)\b", re.I)


def precheck(question: str) -> str | None:
    question = question.replace("\u2019", "'")  # phones type a curly apostrophe
    if CRISIS.search(question):
        return "crisis"
    if EMERGENCY.search(question):
        return "emergency"
    if ADVICE.search(question):
        return "advice"
    return next((kind for kind, pattern in SMALL_TALK.items() if pattern.match(question)), None)
