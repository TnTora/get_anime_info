import requests
import aniparse
import argparse
import json
from pathlib import Path
import webbrowser
from python_mpv_jsonipc import MPV
from scrollList import ScrollList, ScrollStyle
from collections.abc import Sequence

parser = argparse.ArgumentParser()
parser.add_argument("-n", "--native", action="store_true", default=False)
parser.add_argument("--socket", default=None)

args = parser.parse_args()
native = args.native
SOCKET = args.socket

mpv = MPV(start_mpv=False, ipc_socket=SOCKET)

# ------- Get script-opts directory -----------------------------

directory = Path(mpv.expand_path("~~/script-opts/get_anime_info"))

if not directory.is_dir():
    directory.mkdir(parents=True)

# ----------------------------------------------------------

class SharedContext:
    scroll: ScrollList
    style = ScrollStyle(header="{\\fnCourier\\q2\\fs25\\c&Hffffff&}")
    title: str | None = None


db_path = Path(directory, "db.json")
if db_path.is_file():
    with open(db_path) as f:
        db = json.load(f)
else:
    db = {}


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


def get_title(filename: str) -> str | None:
    try:
        temp_result = aniparse.parse(filename)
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


def anilist_search(name: str) -> Sequence:
    variables = {"page": 1, "perPage": 5, "search": name}

    url = "https://graphql.anilist.co"

    response = requests.post(url, json={"query": query, "variables": variables}, timeout=30)
    anilist_results = response.json()["data"]["Page"]["media"]
    # if len(anilist_results) == 0:
    #     return None
    return anilist_results


def build_header(media: dict) -> str:
    scroll_header = "Title: "
    for title_var in media["title"].values():
        if title_var is None:
            continue
        space = "" if scroll_header == "Title: " else "\\h" * 7
        scroll_header += space + title_var + "\\N"

    scroll_header += "\\N\\NStudio:"
    for item in media["studios"]["edges"]:
        scroll_header += " " + item["node"]["name"] + ","

    scroll_header += f'\\NRelease: {media["season"]} {media["seasonYear"]}\\N'
    scroll_header += "\\N\\NVoice Actors:"

    return scroll_header


def build_char_lists(media: dict) -> tuple[list[str], list[str]]:
    ass_list = []
    url_list = []

    for item in media["characters"]["edges"]:
        nativeCH = item["node"]["name"]["native"]
        fullCH = item["node"]["name"]["full"]

        if len(item["voiceActors"]) > 0:
            seiyuu_url = item["voiceActors"][0]["siteUrl"]
            native_seiyuu = item["voiceActors"][0]["name"]["native"]
            full_seiyuu = item["voiceActors"][0]["name"]["full"]
        else:
            seiyuu_url = ""
            native_seiyuu = ""
            full_seiyuu = ""

        url_list.append(seiyuu_url)

        if native:
            temp_native = native_seiyuu or full_seiyuu
            ass_list.append(f"{nativeCH!s:\u3000<18} {temp_native}")
        else:
            ass_list.append(f"{fullCH!s:<25} {full_seiyuu}")

    return ass_list, url_list


def main(name: str = "", *, ask_input: bool = False, ignore_db: bool = False) -> None:
    SharedContext.title = mpv.get_input("Title: ") if ask_input else name

    if SharedContext.title is None:
        return

    if SharedContext.title in db and not ignore_db:
        media = db[SharedContext.title]
    else:
        anilist_results = anilist_search(SharedContext.title)
        if not anilist_results:
            mpv.show_text("No anilist results, try a different title")
            main(ask_input=True)
            return
        media = anilist_results[0]
        # print(json.dumps(media, indent=2))
        db[SharedContext.title] = media
        with open(db_path, "w") as f:
            json.dump(db, f, indent=2)

    scroll_header = build_header(media)
    ass_list, url_list = build_char_lists(media)

    def openLink(cursor: int, list_data: Sequence) -> None:
        webbrowser.open_new(url_list[cursor])

    SharedContext.scroll = ScrollList(
        mpv,
        scroll_header,
        ass_list,
        callback=openLink,
        repeatable=True,
        style=SharedContext.style,
        max_shown=11
    )
    SharedContext.scroll.get_selection()


def change() -> None:
    anilist_results = [] if SharedContext.title is None else anilist_search(SharedContext.title)
    anilist_results_names = [result["title"]["romaji"] for result in anilist_results]
    anilist_results_names.append("Other")

    def chooseTitle(cursor: int, list_data: Sequence) -> None:
        main(list_data[cursor],
             ask_input=list_data[cursor] == "Other",
             ignore_db=True)

    SharedContext.scroll.update(header="Other Anilist results:", list_data=anilist_results_names, callback=chooseTitle, repeatable=False)
    SharedContext.scroll.render()


if __name__ == "__main__":
    title_options: set[str] = set()
    SharedContext.title: str | None = None

    parsedFilename = get_title(mpv.filename)
    parsedMediaTitle = get_title(mpv.media_title)

    if parsedFilename is not None:
        title_options.add(parsedFilename)

    if parsedMediaTitle is not None:
        title_options.add(parsedMediaTitle)

    title_options: list[str] = list(title_options)
    if title_options:
        SharedContext.title = title_options[0]
    if len(title_options) > 1:
        scroll = ScrollList(
            mpv,
            "Multiple possible inputs, select best match",
            title_options,
            callback=lambda x, y: y[x]
        )
        SharedContext.title = scroll.get_selection()

    mpv.bind_key_press("CTRL+f", change, forced=True)

    if SharedContext.title is None:
        mpv.show_text("No Title parsed from filename", 1000)
        main(ask_input=True)
    else:
        main(SharedContext.title)

    mpv.terminate()
