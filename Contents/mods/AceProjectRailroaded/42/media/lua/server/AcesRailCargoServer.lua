require "AcesRailCargoAuthority"
local C = AcesRailCargo

Events.OnClientCommand.Add(function(module, command, player, args)
    if module ~= C.channel then return end
    if not player then return end
    local result, reserveCan, cargoStatus = C.handle(command, player, args)
    sendServerCommand(player, C.channel, "result", {
        car = type(args) == "table" and type(args.car) == "number" and args.car or 0, result = result, action = command,
        slot = type(args) == "table" and type(args.slot) == "number" and args.slot or 0,
        reserveCan = reserveCan, cargoStatus = cargoStatus,
    })
end)
