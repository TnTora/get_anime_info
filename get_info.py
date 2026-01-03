import requests
import aniparse
import argparse
import json
from pathlib import Path
import webbrowser
from python_mpv_jsonipc import MPV
from scrollList import ScrollList, ScrollStyle

parser = argparse.ArgumentParser()
parser.add_argument("-n", "--native", action="store_true", default=False)
parser.add_argument("--socket", default=None)

args = parser.parse_args()
native = args.native
SOCKET = args.socket

# Get directory of current file
directory = Path(__file__).parent
mpv = MPV(start_mpv=False, ipc_socket=SOCKET)


def get_title(s):
    try:
        temp_result = aniparse.parse(s)
        result = temp_result["anime_title"]
        try:
            season = temp_result["anime_season"]
            if season > 1:
                result += f" {season}"
        except KeyError:
            pass
    except KeyError:
        result = None
    return result


query = """
query ($page: Int, $perPage: Int, $search: String) {
    Page (page: $page, perPage: $perPage) {
        pageInfo{
            total
            currentPage
            lastPage
            hasNextPage
        }
        media(search:$search, type:ANIME){
            season
            seasonYear
            title{
                romaji
                english
                native
            }
            studios(isMain:true){
                edges {
                    node {name}
                }
            }
            characters {
                edges {
                    node {
                        name {
                            full
                            native
                        }
                    }
                    voiceActors(language:JAPANESE){
                        name {
                            full
                            native
                        }
                        siteUrl
                    }
                }
            }
        }
    }
}
"""


def anilist_search(name):
    variables = {"page": 1, "perPage": 5, "search": name}

    url = "https://graphql.anilist.co"

    response = requests.post(url, json={"query": query, "variables": variables})
    anilist_results = response.json()["data"]["Page"]["media"]
    if len(anilist_results) == 0:
        return
    return anilist_results


with open(Path(directory, "db.json")) as f:
    db = json.load(f)

scroll = None


def main(name="", ask_input=False, ignore_db=False):
    global scroll, title
    if ask_input:
        title = mpv.get_input("Title: ")
    else:
        title = name

    if title is None:
        return

    if title in db.keys() and not ignore_db:
        media = db[title]
    else:
        anilist_results = anilist_search(title)
        if anilist_results is None:
            mpv.show_text("No anilist results, try a different title")
            main(ask_input=True)
            return
        media = anilist_results[0]
        # print(json.dumps(media, indent=2))
        db[title] = media
        with open(Path(directory, "db.json"), "w") as f:
            json.dump(db, f, indent=2)

    ass = "Title: "
    for i in media["title"].keys():
        if media["title"][i] is None:
            continue
        space = "" if ass == "Title: " else "\\h" * 7
        ass += space + media["title"][i] + "\\N"

    ass += "\\N\\NStudio:"
    for item in media["studios"]["edges"]:
        ass += " " + item["node"]["name"] + ","

    ass += f'\\NRelease: {media["season"]} {media["seasonYear"]}\\N'

    ass += "\\N\\NVoice Actors:"

    ass_list = []
    url_list = []

    for item in media["characters"]["edges"]:
        nativeCH = item["node"]["name"]["native"]
        fullCH = item["node"]["name"]["full"]
        native_seiyuu = (
            ""
            if len(item["voiceActors"]) == 0
            else item["voiceActors"][0]["name"]["native"]
        )
        full_seiyuu = (
            "" if len(item["voiceActors"]) == 0 else item["voiceActors"][0]["name"]["full"]
        )

        if len(item["voiceActors"]) == 0:
            url_list.append("")
        else:
            url_list.append(item["voiceActors"][0]["siteUrl"])

        if native:
            temp_native = native_seiyuu if native_seiyuu is not None else full_seiyuu
            ass_list.append(f"{nativeCH:\u3000<18} {temp_native}")
        else:
            ass_list.append(f"{fullCH:<25} {full_seiyuu}")

    def openLink(cursor, list):
        webbrowser.open_new(url_list[cursor])

    style = ScrollStyle(header="{\\fnCourier\\q2\\fs25\\c&Hffffff&}")
    scroll = ScrollList(
        mpv,
        ass,
        ass_list,
        callback=openLink,
        repeatable=True,
        style=style,
        max_shown=11
    )
    scroll.get_selection()


def change():
    anilist_results = anilist_search(title)
    anilist_results_names = [result["title"]["romaji"] for result in anilist_results]
    anilist_results_names.append("Other")

    def chooseTitle(cursor, list):
        main(list[cursor],
             ask_input=list[cursor] == "Other",
             ignore_db=True)
    scroll.update(header="Other Anilist results:", list_data=anilist_results_names, callback=chooseTitle, repeatable=False)
    scroll.render()


mpv.bind_key_press("CTRL+f", change, forced=True)

title_options = set()
title = None

parsedFilename = get_title(mpv.filename)
parsedMediaTitle = get_title(mpv.media_title)

if parsedFilename:
    title_options.add(parsedFilename)

if parsedMediaTitle:
    title_options.add(parsedMediaTitle)

title_options = list(title_options)
if title_options:
    title = title_options[0]
if len(title_options) > 1:
    scroll = ScrollList(
        mpv,
        "Multiple possible inputs, select best match",
        title_options,
        callback=lambda x, y: y[x]
    )
    title = scroll.get_selection()

# print(f"parsed title: {title}", flush=True)

if title is None:
    mpv.show_text("No Title parsed from filename", 1000)
    main(ask_input=True)
else:
    main(title)

mpv.terminate()
