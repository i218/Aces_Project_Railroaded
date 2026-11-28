require "Vehicles/ISUI/ISVehicleMenu"
require "AcesRailCargoAuthority"
local C = AcesRailCargo
local status, loaded, visible = {}, {}, {}
local nextVisualUpdate = 0

local function receive(player, car, action, result, slot)
    if action == "view" then
        local appearance, receipt = result:match("^([012%-][012%-][012%-][RCAB]?):(.+)$")
        result = appearance or result
        if not result:match("^[012%-][012%-][012%-][RCAB]?$") then return end
        if receipt and #receipt == 36 then
            status[car] = status[car] or {}
            status[car][0] = receipt
        end
        local state = loaded[car] or {"0", "0", "0"}
        for i = 1, 3 do
            local bit = result:sub(i, i)
            if bit ~= "-" then state[i] = bit end
            if bit == "0" and status[car] then status[car][i-1] = "empty" end
        end
        if result:sub(1, 1) ~= "-" then state.presentation = result:sub(4, 4) end
        loaded[car] = state
        return
    end
    if result == "tiesReleased" or result == "tiesSecured" then
        if loaded[car] then loaded[car][slot+1] = result == "tiesSecured" and "2" or "1" end
    end
    if result == "empty" or result == "busy" or #result == 36 then
        status[car] = status[car] or {}
        status[car][slot] = result
    end
    if action ~= "status" then
        local key = #result == 36 and (slot == 0 and "loaded" or "cartLoaded") or result
        player:setHaloNote(getText("IGUI_AcesRailCargo_" .. key))
    end
end

local function send(player, car, action, args)
    args.car = car
    if isClient() then
        sendClientCommand(player, C.channel, action, args)
    else
        receive(player, car, action, C.handle(action, player, args), args.slot or 0)
    end
end

Events.OnServerCommand.Add(function(module, command, args)
    if module == C.channel and command == "result" and type(args.result) == "string" then
        local player = getPlayer()
        if player then receive(player, args.car, args.action, args.result, args.slot or 0) end
    end
end)

local function nearbyVehicles(player, unit, slot)
    local vehicles = getCell():getVehicles():iterator()
    local candidates = {}
    while vehicles:hasNext() do
        local v = vehicles:next()
        local eligible = (slot == 0 and C.canLoadAircraft(v)) or (slot ~= 0 and v:getScriptName() == C.cart)
        if eligible and C.canReachCargoVehicle(player, unit, slot, v) then
            local distance = (v:getX() - player:getX())^2 + (v:getY() - player:getY())^2
            candidates[#candidates+1] = {vehicle = v, id = v:getId(), distance = distance}
        end
    end
    table.sort(candidates, function(a, b)
        if a.distance == b.distance then return a.id < b.id end
        return a.distance < b.distance
    end)
    return candidates
end

local directions = {{key = "left", side = -1}, {key = "right", side = 1}, {key = "rear", side = 0}}
local unloadIcon = "media/ui/vehicles/vehicle_exit.png"

local function unloadAt(player, car, token, side)
    send(player, car, "unload", {slot = 0, side = side, token = token})
end

local function showUnloadRadial(player, car, token)
    local unit = C.unit(car)
    if not unit or not C.near(player, unit, 11) then return end
    local menu = RR.CabMenu.beginMenu(player)
    if not menu then return end
    for _, direction in ipairs(directions) do
        menu:addSlice(getText("IGUI_AcesRailCargo_" .. direction.key), getTexture(unloadIcon),
                      unloadAt, player, car, token, direction.side)
    end
    RR.CabMenu.presentMenu(menu, player)
end

local function offerUnload(player, train)
    local car = C.nearest(player, train)
    if not car then return end
    local unit, speed = C.unit(car)
    if not unit or not speed or speed > .08 or unit.derailed then return end
    local token = status[car] and status[car][0]
    if not token or #token ~= 36 then
        send(player, car, "status", {slot = 0})
        token = status[car] and status[car][0]
    end
    if token and #token == 36 then return car, token end
end

-- Extend Railroader's V wheel when a loaded wagon is within handling reach.
if RR.API.onCabMenu then
    RR.API.onCabMenu(function(train, player, add)
        if not (train and train.id and RR.CabMenu and RR.CabMenu.beginMenu) then return end
        local car, token = offerUnload(player, train.id)
        if car then
            add(getText("IGUI_AcesRailCargo_unloadAircraft"), unloadIcon,
                function(_, who) showUnloadRadial(who, car, token) end)
        end
    end)
end

-- The outside V wheel is also harvested by Viewpoint 1.7 for actual vehicles.
-- Always delegate those calls to the original builder and leave that target
-- and the Viewpoint stand-in untouched.
local originalOutside = ISVehicleMenu.showRadialMenuOutside
function ISVehicleMenu.showRadialMenuOutside(player)
    if not (RR.CabMenu and RR.CabMenu.beginMenu) or not player
        or player:getVehicle() or ISVehicleMenu.getVehicleToInteractWith(player) then
        return originalOutside(player)
    end
    local car, token = offerUnload(player)
    if not car then return originalOutside(player) end
    local menu = RR.CabMenu.beginMenu(player)
    if not menu then return end
    menu:addSlice(getText("IGUI_AcesRailCargo_unloadAircraft"), getTexture(unloadIcon),
                  showUnloadRadial, player, car, token)
    RR.CabMenu.presentMenu(menu, player)
end

local function addOptions(menu, player, car, slot, target)
    send(player, car, "status", {slot = slot})
    local value = status[car] and status[car][slot]
    if not value or value == "busy" then
        menu:addOption(getText("IGUI_AcesRailCargo_busy")).notAvailable = true
    elseif value == "empty" then
        local unit = C.unit(car)
        local candidates = unit and nearbyVehicles(player, unit, slot) or {}
        local key = slot == 0 and "load" or "loadCart"
        local label = getText("IGUI_AcesRailCargo_" .. key)
        local function loadVehicle(_, id)
            send(player, car, "load", {slot = slot, vehicle = id})
        end
        if slot == 0 and #candidates > 1 then
            local option = menu:addOption(label)
            local choices = ISContextMenu:getNew(menu)
            menu:addSubMenu(option, choices)
            for _, candidate in ipairs(candidates) do
                local name = ISVehicleMenu.getVehicleDisplayName(candidate.vehicle)
                choices:addOption(name .. " (" .. candidate.id .. ")", target, loadVehicle, candidate.id)
            end
        elseif candidates[1] then
            menu:addOption(label, target, loadVehicle, candidates[1].id)
        else
            menu:addOption(label).notAvailable = true
        end
    elseif #value == 36 and C.tieDownsEnabled() then
        local rendered = loaded[car] and loaded[car][slot+1]
        local action = rendered == "1" and "secureCargo" or "releaseCargo"
        menu:addOption(getText("IGUI_AcesRailCargo_" .. action), target, function()
            send(player, car, action, {slot = slot, token = value})
        end)
    end

    if not value or #value ~= 36 then return end
    if slot ~= 0 then
        menu:addOption(getText("IGUI_AcesRailCargo_unloadCart"), target, function()
            send(player, car, "unload", {slot = slot, side = 1, token = value})
        end)
    else
        local row = menu:addOption(getText("IGUI_AcesRailCargo_unloadAircraft"))
        local child = ISContextMenu:getNew(menu)
        menu:addSubMenu(row, child)
        for _, direction in ipairs(directions) do
            local side = direction.side
            child:addOption(getText("IGUI_AcesRailCargo_" .. direction.key), target, function()
                unloadAt(player, car, value, side)
            end)
        end
    end
end

Events.OnFillWorldObjectContextMenu.Add(function(playerIndex, context, objects, test)
    if test then return end
    local player = getSpecificPlayer(playerIndex)
    if not player or not player:getCurrentSquare() or player:getVehicle() then return end
    local target = objects and objects[1]
    local square = target and target.getSquare and target:getSquare()
    local car, kind = C.nearest(player, nil, square)
    if not car then return end
    local row = context:addOption(getText("IGUI_AcesRailCargo_menu"))
    local menu = ISContextMenu:getNew(context)
    context:addSubMenu(row, menu)
    addOptions(menu, player, car, 0, target)
    if kind ~= C.kind then return end
    local corners = {"cartLeft", "cartRight"}
    for slot, label in ipairs(corners) do
        local corner = menu:addOption(getText("IGUI_AcesRailCargo_" .. label))
        local child = ISContextMenu:getNew(menu)
        menu:addSubMenu(corner, child)
        addOptions(child, player, car, slot, target)
    end
end)

local function livery(bits)
    local mask = bits and table.concat(bits) or "000"
    if mask == "000" then return "AcesRailFlatcar" end
    if bits and bits[1] ~= "0" then
        if bits.presentation == "C" then return "AcesRailFlatcarCrated" .. mask end
        if bits.presentation == "R" then return "AcesRailFlatcarReverse" .. mask end
        if bits.presentation == "A" then return "AcesRailFlatcarRafale" .. mask end
        if bits.presentation == "B" then return "AcesRailFlatcarRafaleReverse" .. mask end
    end
    if mask == "100" then return "AcesRailFlatcarLoaded" end
    return "AcesRailFlatcarCargo" .. mask
end

local records = {}
Events.OnTick.Add(function()
    local now = getTimestampMs()
    if now < nextVisualUpdate then return end
    nextVisualUpdate = now + 1250
    local p = getPlayer()
    if not p or not RR.Body or not RR.Body.records then return end
    local seen = {}
    for _, record in ipairs(RR.Body.records(records)) do
        for _, unit in ipairs(record.units or {}) do
            if C.isFlatcar(unit.kind) and unit.id and unit.animal then
                local animal = unit.animal
                if (animal:getX()-p:getX())^2 + (animal:getY()-p:getY())^2 < 78^2 then
                    seen[unit.id] = true
                    send(p, unit.id, "view", {withReceipt = true})
                    local skin = livery(loaded[unit.id])
                    local visual = animal:getAnimalVisual()
                    if visual and visual:getSkinTexture() ~= skin then
                        visual:setSkinTextureName(skin)
                        animal:resetModelNextFrame()
                    end
                end
            end
        end
    end
    for car in pairs(visible) do
        if not seen[car] then loaded[car], status[car] = nil, nil end
    end
    visible = seen
end)
Events.OnGameStart.Add(function() status, loaded, visible, nextVisualUpdate = {}, {}, {}, 0 end)
