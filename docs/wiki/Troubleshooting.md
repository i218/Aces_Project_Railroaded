# Troubleshooting

## Updating an existing world

In solo, enable AceProject - Railroaded again in your save's mod list. On a server, replace `AcesRailCargo` with `AceProjectRailroaded` in `Mods=`. Keep Workshop item `3847314390` in `WorkshopItems=`. The update reads the same saved cargo.

## The aircraft is missing or shown as a crate

Make sure its aircraft pack is enabled on the server and clients. Some cargo appearances use meshes and textures from the original aircraft pack. The MiG-29 is intentionally shown in a crate on the short flatcar. If an aircraft pack was disabled while its aircraft was loaded, re-enable the pack before unloading.

## The unload option is blocked

Check that the train is stopped, you are on the same level as the wagon and the target area is loaded and clear. Check the entire footprint for walls, vehicles, people and adjacent railcars. An elevated track or basement can be used when there is a solid unloading area at that same level.

A failed placement can lock its receipt while Railroaded confirms that the incomplete vehicle was removed. Let that check finish before retrying. If the server restarted during a placement and its outcome remains uncertain, preserve the world and logs before requesting help.

## An older load cannot be unloaded

For cargo loaded under Railroaded 0.0.13 or earlier, enable Zombie Buddy and approve Railroaded's Java component on the server or in solo. Unload it once. The next load uses the current save format.

When making a backup, keep the complete world save and the cache's `Lua/AcesRailCargoPlacements` folder. Include the game's vehicle database. For a bug report give the Railroaded, Railroader and Core versions, solo or multiplayer, wagon and aircraft types, load direction, floor level and the relevant server log. [Report an issue](https://github.com/i218/Aces_Project_Railroaded/issues)
