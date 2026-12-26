# cloud_agents

Interactive demos deployed to GitHub Pages, plus a 3D-printable desk bot.

## 3D-printable desk bot

A 99.4 mm PLA figurine lives in [`stl/`](stl/). Print `stl/desk-bot.stl`
standing on its base. Source, preview, and checks:

```bash
pip install -r scripts/requirements-print.txt
python3 scripts/generate_desk_bot.py
python3 scripts/verify_stl.py stl/desk-bot.stl
```

See [`stl/README.md`](stl/README.md) for dimensions and slicer notes.

## Live demos

| Demo | URL | Description |
|------|-----|-------------|
| **Landing** | https://tummalag.github.io/cloud_agents/ | Hub for all demos |
| **NeuroReach Hand IK** | https://tummalag.github.io/cloud_agents/hand-ik/ | 3D biomechanical hand with real-time inverse kinematics |
| **Weather Dashboard** | https://tummalag.github.io/cloud_agents/weather/ | Live Dallas weather forecast |

## NeuroReach — Dual Arm IK Simulation

A cyberpunk-styled 3D dual-arm robot with full kinematic chains: **Shoulder → Elbow → Wrist → End Effector**. Touch the left half of the screen and the left arm reaches; touch the right half and the right arm reaches — independently, in real time using FABRIK inverse kinematics.

**Features:**
- Two full arms with shoulder, elbow, wrist, and hand end effector
- Touch-left / touch-right screen zones control each arm independently
- FABRIK IK solver with natural elbow bending
- Real-time reach feedback per arm

### Local development

```bash
cd hand-ik-sim
npm install
npm run dev
# → http://localhost:5174/cloud_agents/hand-ik/
```

### Build all demos for Pages

```bash
bash scripts/build-pages.sh
# Output: dist-pages/
```
