"""Short Phase-B: bootstrap more labels under CARL policy, retrain, compare once."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import torch
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "data/casablanca/online_results/research_v2/carl_dev_v1"

from race_casablanca.marl.episode_sampler import ProceduralEpisodeGenerator
from race_casablanca.marl.carl import ResidualAdvantageNet, train_residual_model, LabelExample, generate_counterfactual_labels, RaceCARLPolicy, RaceCARLConfig
from race_casablanca.marl.carl_headroom import HeadroomConfig, _incumbent_policy
from race_casablanca.marl.seed_banks import curriculum_regime, episode_train_seed
from race_casablanca.marl.staging import stage_vehicles_causal
from race_casablanca.sim.environment import OnlineSimulator, SimConfig
from race_casablanca.sim.types import RequestStatus

gen = ProceduralEpisodeGenerator.from_release(load_network=True)
# load offline net
ck = torch.load(OUT / "carl_seed0.pt", map_location="cpu", weights_only=False)
net = ResidualAdvantageNet()
net.load_state_dict(ck["state_dict"])

# bootstrap labels under carl policy
hcfg = HeadroomConfig(incumbent_target_soc=0.3, horizon_s=1200, n_synthetic=2, probe_every_s=800, seed=7)
extra = []

class BootPolicy:
    name = "carl_boot"
    def __init__(self):
        self.inner = RaceCARLPolicy(net=net, config=RaceCARLConfig(margin=0.15, seed=7))
        self._last = -1e18
        self.examples = []
    def on_decision(self, obs, actions, reason):
        from race_casablanca.sim.policy_api import FullInfoObservation
        if isinstance(obs, FullInfoObservation) and reason != "message":
            sim = actions._sim
            if sim.now_s - self._last >= hcfg.probe_every_s:
                self._last = float(sim.now_s)
                try:
                    self.examples.extend(generate_counterfactual_labels(sim, hcfg, n_futures=2))
                except Exception:
                    pass
        self.inner.on_decision(obs, actions, reason)

for i in range(4):
    regime = curriculum_regime(i)
    seed = episode_train_seed(9901, 200+i)
    ep = gen.make_episode(regime=regime, seed=seed, n_vehicles=3, energy_binding=(i%2==1), initial_soc=0.5, seed_bank="train")
    ep["metadata"] = {"regime": regime, "episode_index": i, "energy_stress": i%2==1}
    reqs = deepcopy(ep["requests"])
    for r in reqs:
        r.status = RequestStatus.UNRELEASED; r.owner=None
    fleet=dict(ep["fleet"]); fleet["initial_soc"]=0.5
    pol = BootPolicy()
    sim = OnlineSimulator(scenario_id=ep["scenario_id"]+"/boot", graph=ep["graph"], model=ep["model"], requests=reqs, fleet=fleet, depot_node=ep["depot_node"], shift_start_s=ep["shift_start_s"], shift_end_s=ep["shift_end_s"], config=SimConfig(info_mode="full", seed=50+i, initial_soc=0.5, n_vehicles=3, message_delay_s=0, packet_loss_p=0, decision_on_release=True, day="Monday"), policy=pol)
    stage_vehicles_causal(sim, staging_seed=60+i, mode="all_depot")
    sim.run()
    extra.extend(pol.examples)
    print("boot", i, "extra", len(pol.examples), "total_extra", len(extra), flush=True)

# merge with offline labels
raw = json.loads((OUT/"labels.json").read_text(encoding="utf-8"))
merged = []
for e in raw:
    merged.append(LabelExample(x=np.asarray(e["x"],dtype=np.float32), x_b=None if e["x_b"] is None else np.asarray(e["x_b"],dtype=np.float32), target_A=float(e["target_A"]), target_I=float(e["target_I"]), kind=e["kind"], label=e["label"]))
merged.extend(extra)
net2, tr = train_residual_model(merged, epochs=120, seed=0)
torch.save({"state_dict": net2.state_dict(), "train": tr, "n_merged": len(merged)}, OUT/"carl_phaseB_seed0.pt")
print("phaseB train", tr, "n", len(merged), flush=True)

# quick eval 8 eps
rows=[]
for method, pol_factory in [
    ("greedy_0.3", lambda: _incumbent_policy(0.3)),
    ("carl_offline", lambda: RaceCARLPolicy(net=net, config=RaceCARLConfig(margin=0.15))),
    ("carl_phaseB", lambda: RaceCARLPolicy(net=net2, config=RaceCARLConfig(margin=0.15))),
]:
    for i in range(8):
        regime = curriculum_regime(i)
        seed = episode_train_seed(9901, 500+i)
        ep = gen.make_episode(regime=regime, seed=seed, n_vehicles=3, energy_binding=(i%3==2), initial_soc=0.45 if i%3==2 else 0.75, seed_bank="train")
        ep["metadata"]={"regime":regime,"episode_index":i,"energy_stress":i%3==2}
        reqs=deepcopy(ep["requests"])
        for r in reqs: r.status=RequestStatus.UNRELEASED; r.owner=None
        fleet=dict(ep["fleet"])
        if ep["metadata"]["energy_stress"]:
            fleet.update({"initial_soc":0.45,"consumption_wh_per_km":240.0,"usable_battery_kwh":32.0,"peak_charge_power_kw":11.0})
        else:
            fleet["initial_soc"]=0.75
        pol=pol_factory()
        sim=OnlineSimulator(scenario_id=f"{ep['scenario_id']}/{method}", graph=ep["graph"], model=ep["model"], requests=reqs, fleet=fleet, depot_node=ep["depot_node"], shift_start_s=ep["shift_start_s"], shift_end_s=ep["shift_end_s"], config=SimConfig(info_mode="full", seed=70+i, initial_soc=float(fleet["initial_soc"]), n_vehicles=3, message_delay_s=0, packet_loss_p=0, decision_on_release=True, day="Monday"), policy=pol)
        stage_vehicles_causal(sim, staging_seed=80+i, mode="all_depot")
        m=sim.run().to_dict()
        rows.append({"method_id":method,"scenario_id":ep["scenario_id"],"on_time_rate_all":float(m["on_time_rate_all"]),"n_overrides":int(getattr(pol,"n_overrides",0) or 0)})
        print(method, i, rows[-1]["on_time_rate_all"], flush=True)

means={m:float(np.mean([r["on_time_rate_all"] for r in rows if r["method_id"]==m])) for m in ["greedy_0.3","carl_offline","carl_phaseB"]}
# paired
by={}
for r in rows: by.setdefault(r["scenario_id"],{})[r["method_id"]]=r
for m in ["carl_offline","carl_phaseB"]:
    d=[by[s][m]["on_time_rate_all"]-by[s]["greedy_0.3"]["on_time_rate_all"] for s in by if "greedy_0.3" in by[s] and m in by[s]]
    print(m, "mean_delta", float(np.mean(d)), "means", means)
summary={"phaseB_train":tr,"n_merged_labels":len(merged),"means":means,"delta_offline":float(np.mean([by[s]["carl_offline"]["on_time_rate_all"]-by[s]["greedy_0.3"]["on_time_rate_all"] for s in by])),"delta_phaseB":float(np.mean([by[s]["carl_phaseB"]["on_time_rate_all"]-by[s]["greedy_0.3"]["on_time_rate_all"] for s in by]))}
(OUT/"phaseB_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
print(json.dumps(summary,indent=2))
