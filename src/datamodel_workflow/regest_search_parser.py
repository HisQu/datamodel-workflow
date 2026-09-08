def parse_regest_search_query(raw_query: str) -> dict:
    stripped_query = raw_query.strip()
    max_fuzzy_distance = 3

    # Datenstruktur initialisieren 
    or_dict = dict()
    or_dict["type"] = "or"
    or_dict["children"] = []

    and_dict = dict()
    and_dict["type"] = "and"
    and_dict["children"] = []

    or_dict["children"].append(and_dict)

    act_pos = 0

    while act_pos < len(stripped_query):
        if stripped_query[act_pos] == '"': # Phrase oder Fuzzy
            new_pos = stripped_query[act_pos+1:].find('"') + act_pos + 1

            if new_pos == act_pos:
                act_pos = act_pos + 1 # Nicht geschlossenes Anführungszeichen wird ignoriert
                continue

            #checken ob Fuzzy
            if stripped_query[new_pos+1] == "~":
                i = new_pos + 1
                start = i
                while i < len(stripped_query) and stripped_query[i].isdigit():
                    i += 1
                if i > start:
                    distance = int(stripped_query[start:i])
                else:
                    distance = max_fuzzy_distance


                fuzzy_dict = dict()
                fuzzy_dict["type"] = "fuzzy"
                fuzzy_dict["value"] = stripped_query[act_pos+1:new_pos]
                fuzzy_dict["distance"] = distance if distance < max_fuzzy_distance else max_fuzzy_distance

                or_dict["children"][-1]["children"].append(fuzzy_dict)

                act_pos = new_pos + 2 + (i - start)
            else:
                #Einfügen
                phrase_dict = dict()
                phrase_dict["type"] = "phrase"
                phrase_dict["value"] = stripped_query[act_pos+1:new_pos]

                or_dict["children"][-1]["children"].append(phrase_dict)

                act_pos = new_pos + 1
        elif stripped_query[act_pos:act_pos+3].upper() == "AND":
            act_pos = act_pos + 3
        elif stripped_query[act_pos] == " ": # AND
            act_pos = act_pos + 1
        elif stripped_query[act_pos:act_pos+2].upper() == "OR":
            and_dict = dict()
            and_dict["type"] = "and"
            and_dict["children"] = []

            or_dict["children"].append(and_dict)

            act_pos = act_pos + 2
        else: # einzelnes Wort oder Fuzzy

            next_fuzzy = stripped_query[act_pos:].find("~")
            next_word = stripped_query[act_pos:].find(" ")
            next_qoute = stripped_query[act_pos:].find("~")

            valid_values = [x for x in [next_word, next_fuzzy, next_qoute] if x != -1]
            minimum = min(valid_values) if valid_values else -2

            if minimum == next_fuzzy:
                i = minimum + act_pos + 1
                start = i
                while i < len(stripped_query) and stripped_query[i].isdigit():
                    i += 1
                if i > start:
                    distance = int(stripped_query[start:i])
                else:
                    distance = max_fuzzy_distance


                fuzzy_dict = dict()
                fuzzy_dict["type"] = "fuzzy"
                fuzzy_dict["value"] = stripped_query[act_pos:minimum+act_pos]
                fuzzy_dict["distance"] = distance if distance < max_fuzzy_distance else max_fuzzy_distance

                or_dict["children"][-1]["children"].append(fuzzy_dict)

                act_pos = minimum + 1 + act_pos + (i - start)
            elif minimum == next_qoute or minimum == next_word:
                phrase_dict = dict()
                phrase_dict["type"] = "phrase"
                phrase_dict["value"] = stripped_query[act_pos:minimum+act_pos]
                or_dict["children"][-1]["children"].append(phrase_dict)

                act_pos = minimum + 1 + act_pos
            else:
                phrase_dict = dict()
                phrase_dict["type"] = "phrase"
                phrase_dict["value"] = stripped_query[act_pos:]

                or_dict["children"][-1]["children"].append(phrase_dict)

                act_pos = len(stripped_query)

    # Unnötiges OR und ANDs entfernen

    or_dict["children"] = list((x for x in or_dict["children"] if len(x["children"]) != 0))

    new_children = []
    for x in or_dict["children"]:
        if len(x["children"]) == 1:
            new_children.append(x["children"][0])
        else:
            new_children.append(x)

    or_dict["children"] = new_children


    if len(or_dict["children"]) == 1:
        return or_dict["children"][0]

    if len(or_dict["children"]) == 0:
        #return nothing -> sollte eigentlich nicht passieren da eine leere search_syntax nicht mitgegeben wird
        return

    return or_dict


if __name__ == '__main__':
    print(parse_regest_search_query(''))