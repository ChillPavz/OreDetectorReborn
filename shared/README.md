# shared/

Files that several versions ship byte for byte, kept once. Each toolchain folder (`1.21`, `26.x`)
adds the layers that name it to its own source sets; nothing here is a build of its own.

| Folder | Goes into |
|---|---|
| `java/`, `resources/` | every version and every loader (common code, art, data, lang) |
| `loaders/<loader>/{java,resources}` | every version of that loader |
| `eras/<versions>/<module>/{java,resources}` | only the versions named, joined by `+` (`1.21.11+26.x`) |
| `gradle/shared-sources.gradle` | applied by every module: adds the `loaders/` and `eras/` folders that name it |
| `tools/` | Python the build checks import (which version is being checked, and where its files live) |

A version's name is `version_band` (`26.x`) where its folder sets one, otherwise its
`minecraft_version` (`1.21.1`, `1.21.11`). Access transformers and access wideners stay in each
toolchain folder, where the build plugins expect them.
