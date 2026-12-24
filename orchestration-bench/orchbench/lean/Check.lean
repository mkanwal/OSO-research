import Lean
import Lean.Replay
/-! Trusted Lean checker. Run in a clean folder that holds our own Task.olean and Steps.olean and the
agent's Solution.olean. Usage: check GOAL [piece ...] [-- assumed-node ...]; prints one JSON line.
GOAL is `Target` or `S_<node>`. Every constant is sent through the kernel again on top of `Init`. -/
open Lean

def standard : List Name := [``propext, ``Quot.sound, ``Classical.choice]

partial def visit (m : ConstMap) (n : Name) : StateM (NameSet × Array Name) Unit := do
  if (← get).1.contains n then return
  modify fun (s, a) => (s.insert n, a)
  match m.find? n with
  | none => modify fun (s, a) => (s, a.push n)
  | some ci =>
    if ci matches .axiomInfo _ then modify fun (s, a) => (s, a.push n)
    for c in ci.type.getUsedConstants do visit m c
    if let some v := ci.value? (allowOpaque := true) then for c in v.getUsedConstants do visit m c
    if let .inductInfo i := ci then for c in i.ctors do visit m c

def table (m : ModuleData) : Std.HashMap Name ConstantInfo :=
  (m.constNames.zip m.constants).foldl (fun h (n, c) => h.insert n c) {}

def reply (ok : Bool) (why : String) (rest : List (String × Json) := []) : IO UInt32 := do
  IO.println (Json.mkObj ([("ok", toJson ok), ("why", toJson why)] ++ rest)).compress
  return 0

unsafe def main (args : List String) : IO UInt32 := do
  let goalName :: rest := args | return 3
  let pieces := rest.takeWhile (· != "--")
  let assumed := (rest.dropWhile (· != "--")).drop 1
  initSearchPath (← findSysroot)
  let base ← importModules #[{module := `Init}] {} 0 (loadExts := false)
  let (tm, _) ← readModuleData "Task.olean"
  let (gm, _) ← readModuleData "Steps.olean"
  let (sm, _) ← readModuleData "Solution.olean"
  let ours := (table gm).fold (fun h n c => h.insert n c) (table tm)
  let sub := table sm
  for i in sm.imports do
    unless [`Init, `Task, `Steps].contains i.module do return ← reply false s!"import {i.module}"
  for (n, _) in sub do
    if ours.contains n || base.contains n then return ← reply false s!"redefines {n}"
  let env ← base.toKernelEnv.replay ours
  let env ← try env.replay sub catch e => return ← reply false s!"kernel: {e}"
  let m := env.constants
  let S (x : String) : Name := .str `T s!"S_{x}"
  let assumeOk (a : Name) := assumed.any fun x =>
    a == .str .anonymous x && (ours[S x]?).any fun d => (m.find? a).any fun c =>
      c.type == .const (S x) [] || some c.type == d.value?
  -- names of bad axioms or missing constants a theorem rests on, and everything it reaches
  let trace (n : Name) : NameSet × List Name :=
    let (_, (seen, ax)) := (visit m n).run ({}, #[])
    (seen, ax.toList.filter fun a => !(standard.contains a || assumeOk a))
  let own (x : String) : Name := .str (.str .anonymous s!"P_{x}") x
  let status := pieces.map fun x =>
    match m.find? (own x) with
    | none => (x, "missing")
    | some c => match (trace (own x)).2 with
      | a :: _ => (x, s!"axiom {a}")
      | [] => (x, if c matches .thmInfo _ then "ok" else "not a theorem")
  -- which of our reference steps each piece states, exactly
  let steps := (table gm).toList.filterMap fun (n, c) => match n, c with
    | .str `T s, .defnInfo d => if s.startsWith "S_" then some ((s.drop 2).toString, n, d.value) else none
    | _, _ => none
  let matched := pieces.filterMap fun x => do
    let c ← m.find? (own x)
    let (s, _, _) ← steps.find? fun (_, n, v) => c.type == v || c.type == .const n []
    return (x, toJson s)
  let info := [("pieces", Json.mkObj (status.map fun (x, s) => (x, toJson s))), ("matched", Json.mkObj matched)]
  let some g := m.find? `goal | return ← reply false "missing" info
  let want : Name := .str `T goalName
  unless ours.contains want do return 3
  unless (g matches .thmInfo _) && g.levelParams.isEmpty && g.type == .const want [] do
    return ← reply false "wrong statement" info
  let (seen, bad) := trace `goal
  if let a :: _ := bad then return ← reply false s!"axiom {a}" info
  reply true "ok" (("used", toJson (pieces.filter fun x => seen.contains (own x))) :: info)
