"""French words for keyword search, used when the installed map or library is for France.

The French library is in French, but the person asking may write in either language, so an English word also finds its
French one. The index (FTS5, unicode61) already folds accents and splits at apostrophes: "l'eau" is stored as "l" and
"eau", and "inondé" as "inonde". The words here are written without accents for the same reason.
"""
import re
import unicodedata

STOP = set('au aux avec ce ces cet cette comment dans de des du elle elles en est et etre fait faire faut il ils je la le les leur '
           'lui ma mais me mes moi mon ne nos notre nous ou par pas peut peux plus pour pourquoi quand que quel quelle quelles '
           'quels qui quoi sa sans se ses si son sont suis sur ta te tes toi ton tu un une va vos votre vous ya ai as avoir '
           'dois doit etes sommes ont cas combien garder moins tres trop y'.split())
ELISION = re.compile(r"^(?:l|d|j|m|t|s|c|n|qu|jusqu|lorsqu|puisqu|quelqu)'(?=\w)")

ASKED = re.compile(r"(?<=\w)(?:-t)?-(?:je|tu|il|elle|on|nous|vous|ils|elles|ce)$")

# Everyday words -> words the French documents use. English words are here too.
SYN = {
    'eau': ['eau potable', 'robinet'], 'water': ['eau'], 'drinking': ['eau potable', 'boire'], 'robinet': ['eau potable'],
    'boil': ['bouillir', 'ebullition'], 'bouillir': ['ebullition'],
    'inondation': ['inondations', 'crue', 'crues'], 'inonde': ['inondation', 'crue'], 'crue': ['crues', 'inondation'],
    'flood': ['inondation', 'inondations', 'crue'], 'flooding': ['inondation', 'crue'],
    'feu': ['incendie', 'feux'], 'incendie': ['incendies', 'feu', 'feux'], 'fire': ['incendie', 'feu'], 'wildfire': ['feu de foret', 'feux de foret'],
    'foret': ['feux de foret'], 'fumee': ['fumees'], 'smoke': ['fumee', 'fumees'],
    'seisme': ['seismes', 'tremblement de terre', 'secousse'], 'tremblement': ['seisme'], 'earthquake': ['seisme', 'seismes'],
    'tempete': ['tempetes', 'vents violents', 'vent'], 'storm': ['tempete', 'orage'], 'orage': ['orages', 'foudre'],
    'lightning': ['foudre'], 'foudre': ['orage', 'orages'], 'vent': ['vents violents', 'tempete'],
    'neige': ['verglas', 'neige-verglas'], 'snow': ['neige'], 'verglas': ['neige'], 'avalanche': ['avalanches'],
    'canicule': ['fortes chaleurs', 'vague de chaleur'], 'chaleur': ['canicule', 'chaleurs'], 'chaud': ['chaleur', 'canicule'],
    'heatwave': ['canicule'], 'heat': ['chaleur', 'canicule'], 'froid': ['grand froid', 'hypothermie'], 'cold': ['froid', 'hypothermie'],
    'chauffage': ['chauffer', 'poele'], 'heating': ['chauffage'], 'poele': ['chauffage'],
    'monoxyde': ['monoxyde de carbone', 'intoxication'], 'carbon': ['monoxyde de carbone'], 'co': ['monoxyde de carbone'],
    'gaz': ['fuite de gaz'], 'gas': ['gaz'], 'fuite': ['fuites'],
    'courant': ['electricite', 'coupure'], 'electricite': ['courant', 'coupure'], 'panne': ['coupure', 'electricite'],
    'coupure': ['coupures', 'electricite'], 'blackout': ['coupure', 'electricite'], 'power': ['electricite', 'courant'], 'outage': ['coupure'],
    'frigo': ['refrigerateur'], 'fridge': ['refrigerateur'], 'congelateur': ['congele', 'surgele'], 'freezer': ['congelateur'],
    'manger': ['nourriture', 'aliments', 'alimentation'], 'food': ['nourriture', 'aliments', 'alimentation'],
    'kit': ["kit d'urgence"], 'sac': ["kit d'urgence"],
    'saigne': ['hemorragie', 'saignement'], 'saignement': ['hemorragie'], 'sang': ['hemorragie', 'saignement'], 'bleeding': ['hemorragie', 'saignement'],
    'coupe': ['plaie', 'saignement'], 'cut': ['plaie', 'saignement'], 'plaie': ['plaies'], 'brulure': ['brulures'], 'burn': ['brulure', 'brulures'],
    'etouffe': ['etouffement', 'obstruction'], 'choking': ['etouffement', 'obstruction'],
    'inconscient': ['perte de connaissance', 'position laterale'], 'unconscious': ['perte de connaissance', 'inconscient'],
    'respire': ['respiration', 'arret cardiaque'], 'massage': ['massage cardiaque', 'compressions thoraciques'], 'cpr': ['massage cardiaque', 'arret cardiaque'],
    'coeur': ['cardiaque', 'infarctus'], 'heart': ['cardiaque'], 'avc': ['accident vasculaire cerebral'], 'stroke': ['avc', 'accident vasculaire cerebral'],
    'empoisonnement': ['intoxication', 'antipoison'], 'poison': ['empoisonnement', 'antipoison', 'intoxication'],
    'numero': ["numeros d'urgence"], 'numeros': ["numeros d'urgence"],
    '911': ['112', "numeros d'urgence"], 'emergency': ['urgence'], 'pompier': ['pompiers', '18'], 'pompiers': ['18'], 'ambulance': ['samu', '15'],
    'police': ['17'], 'sirene': ['sirenes', "signal national d'alerte"], 'siren': ['sirene', 'sirenes'], 'alerte': ['fr-alert', 'alertes'], 'alert': ['alerte'],
    'call': ["numeros d'urgence", 'appeler'], 'number': ["numeros d'urgence"], 'appeler': ["numeros d'urgence"], 'secours': ["numeros d'urgence"],
    'elderly': ['personnes agees'], 'agee': ['agees'], 'agees': ['agee'], 'voisin': ['voisins', 'entraide'], 'pluie': ['eau de pluie'], 'rain': ['pluie'], 'rainwater': ['eau de pluie'],
    'nucleaire': ['iode', 'radioactif'], 'nuclear': ['nucleaire', 'iode'], 'iode': ["comprimes d'iode"], 'iodine': ['iode'],
    'usine': ['industriel', 'seveso'], 'chemical': ['chimique', 'industriel'], 'chimique': ['industriel'],
    'barrage': ['rupture de barrage'], 'dam': ['barrage'], 'volcan': ['eruption', 'volcanique'], 'volcano': ['volcanique', 'eruption'],
    'attentat': ['terroriste', 'attaque'], 'terrorist': ['terroriste', 'attentat'], 'abri': ["mise a l'abri", 'confinement'], 'shelter': ["mise a l'abri", 'abri'],
    'evacuer': ['evacuation'], 'evacuate': ['evacuation', 'evacuer'], 'bebe': ['nourrisson', 'enfant'], 'baby': ['nourrisson', 'bebe'],
}
PHRASES = [
    (r"en finir|envie de mourir|veu[xt] mourir|me tuer|se tuer|suicid\w*|kill (myself|himself|herself)|end my life|want to die",
     ['suicide', 'prevention du suicide', '3114']),
    (r"(coupure|panne) (d'|de )?(electricite|courant)|plus (d'|de )?(electricite|courant)|power (cut|outage)|no (power|electricity)",
     ["coupure d'electricite", 'coupures', 'electricite']),
    (r"(coupure|panne) d'eau|plus d'eau|no (running )?water", ["coupure d'eau", 'eau potable', 'eau']),
    (r"mal (a la|dans la) poitrine|crise cardiaque|heart attack|chest pain", ['infarctus', 'douleur thoracique', 'cardiaque']),
    (r"ne respire (pas|plus)|not breathing", ['arret cardiaque', 'massage cardiaque', 'respire']),
    (r"feux? de foret|forest fire", ['feux de foret', 'feu de foret', 'incendie']),
    (r"odeur de gaz|sen[st] le gaz|smell gas|gas leak", ['odeur de gaz', 'fuite de gaz', 'gaz']),
    (r"tremblement de terre", ['seisme', 'seismes', 'tremblement de terre']),
]


def fold(text):
    """Lower case, no accents, straight apostrophes: how the index stores words."""
    text = unicodedata.normalize('NFKD', text.lower().replace('\u2019', "'").replace('œ', 'oe'))
    return ''.join(c for c in text if not unicodedata.combining(c))


def bare(word):
    """The word without its elided article or the pronoun of a question: l'eau -> eau, est-elle -> est, a-t-il -> a."""
    return ASKED.sub('', ELISION.sub('', word))


def forms(word):
    """The word, its synonyms, and its simple singular or plural."""
    out = [word] + SYN.get(word, [])
    if len(word) > 3 and word[-1] in 'sx':
        out += [word[:-1]] + SYN.get(word[:-1], [])
    elif len(word) > 3 and word.isalpha():
        out.append(word + 's')
    return list(dict.fromkeys(out))


def query_groups(q, english_stop=frozenset()):
    """(words, groups) in the shape server.query_groups returns: each group is one idea and its other words."""
    q, ideas = fold(q), []
    for rx, group in PHRASES:
        if re.search(rx, q):
            ideas.append(group)
            q = re.sub(rx, ' ', q)
    words = [bare(w.strip("'-")) for w in re.findall(r"[\w'-]+", q)]
    words = [w for w in words if w]
    # An elided letter and a lone "y" or "a" say nothing. A digit may be a number to call.
    content = [w for w in words if w not in STOP and w not in english_stop and (len(w) > 1 or w.isdigit())] or ([] if ideas else words)
    return [g[0] for g in ideas] + content, ideas + [forms(w) for w in content]
