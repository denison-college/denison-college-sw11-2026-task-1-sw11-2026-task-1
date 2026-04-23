import os
from tinydb import TinyDB
import game

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__)) # Get the directory where this script is located to avoid duplicates when run from different locations.
db = TinyDB(os.path.join(SCRIPT_DIR, 'db.json'))

# Valid curses colours
VALID_COLOURS = ["black", "white", "red", "green", "yellow", "blue", "magenta", "cyan"]

if db.all():
    # Load settings from the database
    data = db.all()[0]
    game_settings = data['settings']
    game_colours = data['colours']
    sound_enabled = data['sound_enabled']
    
    # Ensure all required keys exist (for backwards compatibility)
    default_settings = {
        "flag_symbol": "X",
        "mine_symbol": "O",
    }
    for key, value in default_settings.items():
        if key not in game_settings:
            game_settings[key] = value
else:
    # First run - use defaults and save to the database
    game_settings = {
        "flag_symbol": "X",
        "mine_symbol": "O",
    }
    sound_enabled = True
    game_colours = {
        "background": "black",
        "text": "white",
        "flag": "red",
        "mine": "green",
        "title": "yellow",
        "mine_count": "blue",
        "timer_colour": "magenta",
        "1": "blue",
        "2": "green",
        "3": "red",
        "4": "blue",
        "5": "red",
        "6": "cyan",
        "7": "magenta",
        "8": "white"
    }
    db.insert({'settings': game_settings, 'colours': game_colours, 'sound_enabled': sound_enabled})

def help_menu():
    help_text = f'''The following are symbols used to represent those
found in other versions of minesweeper, as they will
appear in game:

{game_settings["flag_symbol"]} - flagged cell
{game_settings["mine_symbol"]} - mine

The appearance of your symbols are customisable, this can be done by typing the 'settings' command in the main menu.
'''
    os.system('cls' if os.name == 'nt' else 'clear')
    ui = input("Are you familiar with the rules of minesweeper? (y/n) ")
    if ui.casefold() != "y":
        print("Here's a video that explains the rules:")
        print("https://www.youtube.com/watch?v=dvvrOeITzG8")
        print(help_text)
    else:
        print(help_text)
    input("Press enter to return to the main menu.")
def settings_update():
    db.update({'settings': game_settings})
    db.update({'colours': game_colours})
    db.update({'sound_enabled': sound_enabled})
    #The following is for debug purposes only.
def settings():
    def symbol_settings():
        global game_settings
        while True:
            os.system('cls' if os.name == 'nt' else 'clear')
            print(f'''
Current symbols:

flag symbol: {game_settings["flag_symbol"]}
mine symbol: {game_settings["mine_symbol"]}

Type the name of the symbol you would like to change.
Press Enter or type R to return to the settings menu.
        ''')
            ui = input().strip()

            if ui == "" or ui.casefold() == "r":
                return None
            elif ui not in game_settings:
                print("Invalid symbol name.")
                input("Press enter to try again.")
            else:
                print(game_settings[ui])
                new_value = input(f"Enter the new value for {ui} (or press Enter to cancel): ")

                if new_value == "":
                    print("No changes made.")
                else:
                    game_settings[ui] = new_value
                    print(f'The new value for {ui} is {new_value}')
                settings_update()
                input('Press enter to continue.')

    def colour_settings(): #TODO: clean up valid colours
        global game_colours

        while True:
            os.system('cls' if os.name == 'nt' else 'clear')
            print(f'''
Current colours:

valid colours: {VALID_COLOURS} 

text: {game_colours["text"]}
flag: {game_colours["flag"]}
mine: {game_colours["mine"]}
mine_count: {game_colours["mine_count"]}
1: {game_colours["1"]}
2: {game_colours["2"]}
3: {game_colours["3"]}
4: {game_colours["4"]}
5: {game_colours["5"]}
6: {game_colours["6"]}
7: {game_colours["7"]}
8: {game_colours["8"]}

Type the name of the colour setting you would like to change.
Press Enter or type R to return to the settings menu.
        ''')
            ui = input().strip()

            if ui == "" or ui.casefold() == "r":
                return None
            elif ui not in game_colours:
                print("Invalid colour setting name.")
                input("Press enter to try again.")
            else:
                print(game_colours[ui])
                new_value = input(f"Enter the new value for {ui} (or press Enter to cancel): ")

                if new_value == "":
                    print("No changes made.")
                elif new_value.casefold() not in VALID_COLOURS:
                    print("That is an invalid colour")
                    input("Press enter to retry.")
                else:
                    game_colours[ui] = new_value.casefold()
                    print(f'The new value for {ui} is {new_value.casefold()}')
                    settings_update()
                    input('Press enter to continue.')

    while True:
        os.system('cls' if os.name == 'nt' else 'clear')
        print('''
Settings:
Choose a category:

[1]: Colour customisation
[2]: Symbol customisation

[R]: Return
    ''')

        option = input().strip()

        if option == "2":
            symbol_settings()

        elif option == "1":
            colour_settings()

        elif option.casefold() == 'r' or option == "":
            return None

        else:
            print("Invalid option.")
            input("Press enter to try again.")

dispatch_table = {  # The dispatch table should contain an entry of every command that can be called.
    "settings": settings,
    "?": help_menu,
}

def main_menu(invoked_from):  # This (mediocre) code checks if the main menu is being run on startup or midgame
                              # (if that ever happens, not sure why I would implement this), and changes the quit option accordingly.
    if invoked_from == "ingame":
        option = "Return"
        option_key = "R"
    elif invoked_from == "startup":
        option = "Quit"
        option_key = "Q"
    else:
        option = "Quit"
        option_key = "Q"

    while True:
        os.system('cls' if os.name == 'nt' else 'clear')
        print(f'''Welcome to minesweeper - terminal edition.
Select a difficulty by entering the associated number, or enter a command.

[1]: Easy
[2]: Medium
[3]: Hard

[{option_key}]: {option}

For information on how to play this game, and commands supported in this menu, type '?'.\n''')

        command_input = input("Select an option or enter a command:\n").strip()
        handler = dispatch_table.get(command_input)  # Uses get to get the input command from the dispatch table.
        input_casefold = command_input.casefold()  # allows the user to enter the quit option in any case.
        if input_casefold == option_key.casefold():
            exit()
        elif handler:  # Checks if the handler successfully called a command and produces an error if it was not.
            handler()
        else:
            try:
                return int(command_input)
            except ValueError:
                print("Command not recognised.")
                input("Press enter to continue.")

difficulty=main_menu("startup")
game.run(difficulty, game_settings, game_colours,)