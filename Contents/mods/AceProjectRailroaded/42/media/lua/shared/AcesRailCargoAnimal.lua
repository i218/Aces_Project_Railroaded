require "Definitions/animal/RR_BX40Definitions"

local function defineCar(A, kind, model)
    local car = copyTable(A.animals.rr_car_bx40)
    car.bodyModel, car.bodyModelSkel, car.bodyModelSkelNoHead = model, model, model
    car.bodyModelHeadless = model
    car.modelscript = model
    car.group, car.stages = kind, {[kind] = {ageToGrow = 360}}
    car.breeds = {rr = {name = "rr", texture = "AcesRailFlatcar", textureMale = "AcesRailFlatcar"}}
    A.animals[kind] = car
    A.stages[kind] = {stages = car.stages}
    A.genome[kind] = A.genome.cow
    A.breeds[kind] = {breeds = car.breeds}
end

local function define()
    local A = AnimalDefinitions
    if not (A and A.animals and A.animals.rr_car_bx40) then return end
    defineCar(A, "rr_car_aces_f16", "AcesRailFlatcar")
    defineCar(A, "rr_car_aces_f16_only", "AcesRailFlatcarAircraft")
    return true
end

if not define() then Events.OnGameBoot.Add(define) end
