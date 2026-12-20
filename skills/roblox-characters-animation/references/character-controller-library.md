# Character Controller Library (CCL) — beta

Source: Roblox "Character Controller Library" and "Custom abilities" docs (2026). Beta: enable
**File → Beta Features → AvatarAbilities Character Controller Library**, then **Avatar Settings →
Movement → Abilities → Character Controller Library**. APIs may change; re-check the docs.

## Concepts

- **Ability**: a table (`AvatarAbilities.AbilityDefinition`) in a ModuleScript shared by server and client.
- **Labels**: named bits in a 64-bit world mask. Active abilities broadcast `Labels`; `TimedLabels`
  (`OnStart`, `OnStop` with durations in seconds, `Consumes` list) broadcast or remove labels temporarily.
- **Sensors**: engine facts such as `Identifiers.Sensor.Ground`.
- **Conditions**: `StartsWhen` / `RunsWhile` built from labels, sensors, and `Rule.All`, `Rule.Any`, `Rule.Not`
  (`Not` takes a single label). They compile to bitmask math.
- **Conflicts**: `Blocks`, `Stops`, `Suspends`, `ExclusiveGroup`.
- **Input**: `{ InputName = "Dash", Mode = "Press", ActionSlot = 5 }` — injected into `StartsWhen`.
- **Callbacks**: `OnSetup`, `OnStart`, `OnUpdate`, `OnStop`, `OnTeardown` with
  `(managerCtx: AvatarAbilities.ManagerContext, abilityCtx: AvatarAbilities.AbilityContext)`.
  `managerCtx.AbilityOwner` is the character; `abilityCtx.Config` / `abilityCtx.State` hold per-ability config and replicated state.

## Custom dash ability

```luau
-- ReplicatedStorage/CustomAbilities/Dash (ModuleScript)
local AvatarAbilities = require("@rbx/AvatarAbilities")
local Identifiers = AvatarAbilities.Identifiers
local Rule = AvatarAbilities.Rule
local Sensor = Identifiers.Sensor
local All, Not = Rule.All, Rule.Not

local Dash: AvatarAbilities.AbilityDefinition = {
	Name = "Dash",
	Labels = { "Dashing" },
	StartsWhen = All(Sensor.Ground, Not("DashCooldown")),
	RunsWhile = "DashWindow",
	Input = { InputName = "Dash", Mode = "Press", ActionSlot = 5 },
	TimedLabels = {
		OnStart = { DashWindow = 0.2 }, -- active for 0.2 s
		OnStop = { DashCooldown = 1.0 }, -- then 1 s cooldown
	},
}

function Dash.OnStart(managerCtx: AvatarAbilities.ManagerContext, _abilityCtx: AvatarAbilities.AbilityContext)
	local rootPart = managerCtx.AbilityOwner.PrimaryPart
	if rootPart then
		rootPart:ApplyImpulse(managerCtx.RootLookVector * 80 * rootPart.AssemblyMass)
	end
end

return Dash
```

## Registering abilities (server)

```luau
--!strict
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local AvatarAbilities = require("@rbx/AvatarAbilities")

local CUSTOM_ABILITIES = {
	ReplicatedStorage.CustomAbilities.Dash,
}

local function onCharacterAdded(character: Model)
	local actor = character:WaitForChild("AbilityManagerActor", 10)
	if not actor then
		return
	end
	while not actor:IsDescendantOf(game) do
		actor.AncestryChanged:Wait()
	end
	for _, abilityModule in CUSTOM_ABILITIES do
		AvatarAbilities.addAbilityForCharacter(character, abilityModule) -- pass the module, don't require it
	end
end

local function onPlayerAdded(player: Player)
	player.CharacterAdded:Connect(onCharacterAdded)
	if player.Character then
		task.spawn(onCharacterAdded, player.Character)
	end
end

Players.PlayerAdded:Connect(onPlayerAdded)
for _, player in Players:GetPlayers() do
	onPlayerAdded(player)
end
```

Callbacks run in both the predicted client simulation and the authoritative server simulation: keep
them deterministic (no `math.random` without shared seeds, no client-only state).

## Object interaction (Studio beta, December 2026)

Default abilities `Grab`, `Hold`, `Throw`, `OrientHeld`, `PositionHeld`, and `TriggerHeld` appear in the
character's `Abilities` folder. They need R15 and `Workspace.AuthorityMode = Server` (they don't work with
`Automatic`), and they don't work while a `Tool` is equipped. Nothing happens until you tag objects
(CollectionService tags on the part, or on the `Model` for multi-part objects):

| Tag | Effect |
| --- | --- |
| `Holdable` / `NotHoldable` | Can or can't be picked up (E to grab, Q to drop by default). |
| `Throwable` | Can be thrown from the preferred hand (hold left click to aim). |
| `TargetableByThrow` | Aim locks onto this part, like a hoop. |
| `Orientable` / `Positionable` | Can be rotated (F) or repositioned (G) while held one-handed. |

- Grips: a `PrimaryGrip` attachment means one hand; adding a `SecondaryGrip` means two.
- Settings are script-only for now: `PhysicalHold` on `Hold` (false locks objects steady), `ExclusiveHold`
  on `Grab` (false lets players share an object), and `ShowArc`, `LobAngle`, `MaxImpulse`, `UseAimCamera`
  in `Throw`'s configuration.
- **Trigger** does nothing by itself: add a `BindableEvent` named `ActivatedEvent` (and optionally
  `DeactivatedEvent`) to the object; both pass the character. A client can fire its own BindableEvents, so
  keep anything gameplay-critical in a server Script.
- Slot 4's keyboard key is now E (was R). An ability that wants a taken action slot goes to the overflow
  menu (M on keyboard, D-pad Up on gamepad). Icons follow the ability's `UIState` (`Hidden`, `Disabled`,
  `Active`, `Normal`), and the Controls HUD and Help page label abilities with `DisplayName`.

## High-Fidelity Motion (Studio beta, December 2026)

Select **Avatar Settings → Movement → Motion System → High-Fidelity**, then set `Workspace.UseFixedSimulation`
and `Workspace.PlayerScriptsUseInputActionSystem` to `Enabled`. It works with both authority modes. Movement
carries momentum, so stops and turns aren't instant: avoid it for precision platformers. Not supported yet:
custom or player-equipped animation overrides, climbing, swimming, and non-default speeds. Classic Movement
stays supported and is unchanged for published games.
