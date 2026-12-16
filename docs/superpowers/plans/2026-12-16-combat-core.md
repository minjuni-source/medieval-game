# 전투 코어 구현 계획 (계획 1)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 훈련장 맵에서 1인칭 플레이어가 결투 상대 한 명과 방향 베기·막기로 싸우고, 마나·체열·무기 내구도 규칙이 실제로 작동하며, 하급 철검이 강한 일격에 부러지는 플레이 가능한 전투 프로토타입을 만든다.

**Architecture:** 규칙 계산(마나, 열, 충돌, 피격, 해금)은 월드에 의존하지 않는 순수 C++ 함수와 구조체로 만들어 자동화 테스트로 검증한다. 액터 컴포넌트(전투, 몸 상태, 경지)는 이 계산 함수를 호출만 한다. 조정이 잦은 수치는 전부 데이터 에셋에 둔다.

**Tech Stack:** Unreal Engine 5.8, C++, Enhanced Input, UE Automation Test(`IMPLEMENT_SIMPLE_AUTOMATION_TEST`), Xcode, macOS(Apple Silicon), Git LFS

**Spec:** `docs/design.md`, `docs/world-setting.md` 2장·4장 (규칙과 수식), `docs/story.md` 1막 (검이 부러지는 장면)

## 이 계획의 범위

`design.md` 10장의 첫 버전(프롤로그~1막)은 서로 독립적인 부분이 많아 계획을 나눈다.

| 계획 | 내용 | 상태 |
|---|---|---|
| **1. 전투 코어 (이 문서)** | 프로젝트 기반, 마나·열·무기·경지 규칙, 1인칭 방향 전투, 결투 AI, 훈련장 | 작성 |
| 2. 하르벤 도시와 프롤로그 | 성벽 도시 레벨, 이동·상호작용, NPC, 군대 입성 행렬 | 계획 1 완료 후 작성 |
| 3. 그날 밤 | 소드마스터급 싸움 연출, 건물 붕괴, 화재, 위험 회피 | 계획 2 완료 후 작성 |
| 4. 도주와 강가의 결투 | 말하는 검 튜토리얼, 수로 탈출, 강가 1:1 결투와 검 파손 컷신, 부위별 피격 반응 애니메이션 | 계획 3 완료 후 작성 |

스토리와 세부 세계관은 제작과 함께 다듬는다(사용자 결정). 이 계획은 그것을 기다리지 않는다.

## 실행 환경

- 이 계획은 **사용자의 Mac에서 실행하는 Claude Code**가 수행한다. 빌드와 테스트에 Xcode와 언리얼 에디터가 필요하기 때문이다.
- 사용자 손이 필요한 단계(앱 설치, 에디터에서 버튼 누르기)는 **[사용자]**로 표시한다. 실행자는 그 단계에서 멈추고 쉬운 말로 무엇을 누를지 안내한다.
- 사용자는 게임 개발 초보다. 안내는 한국어로, 메뉴 이름과 버튼 이름을 그대로 쓴다.

## Global Constraints

- 엔진: Unreal Engine **5.8** (Epic Games Launcher 설치본, 기본 경로 `/Users/Shared/Epic Games/UE_5.8`)
- OS/기기: macOS, Mac mini **M6 칩, 통합 메모리 16GB**
- Xcode: Epic의 macOS 개발 요구사항 페이지에 적힌 UE 5.8 권장 버전. 2026-12 기준 문서는 Xcode 26.1.1 권장, 26.0 이상 필요, **26.4는 호환되지 않음**
- 모듈 이름 `MedievalGame`, 이 프로젝트가 새로 만드는 C++ 타입은 접두사 `MG` (`UMG…`, `FMG…`, `EMG…`, `AMG…`)
- 규칙 계산은 순수 함수로 두고, 수치는 데이터 에셋(`UPrimaryDataAsset`)에 둔다. 코드에 하드코딩하는 수치는 `world-setting.md`가 고정한 값(배율, 임계값, 공식)뿐이다
- 공식은 `world-setting.md`와 글자 그대로 일치해야 한다:
  - 회복률 = 기본 회복률 × 환경 마나 밀도 × 호흡 상태 배율
  - 오러 세기 A = 사용 출력 × η × σ
  - 체열 증가/초 = 사용 출력 × (1 − η)
  - 무기 열 증가/초 = 흘려보낸 마나 × (1 − σ)
- 그래픽: 나나이트, 루멘, 가상 섀도 맵 켬. 업스케일링은 TSR. 목표 1080p 60fps (M6)
- 메모리 예산: 텍스처 기본 2K, 1인칭 손·무기만 4K
- 틱 최소화: 컴포넌트 틱은 필요할 때만 켜고, 몸 상태 갱신은 `TickInterval = 0.1`초
- 게임 내 글자는 한국어
- 저작권: 웹툰 원작의 이름·인물·사건·고유 설정을 쓰지 않는다
- 바이너리 에셋(`.uasset`, `.umap`)은 Git LFS로 관리한다

## Claude가 정한 수치 (문서에 범위만 있던 값)

`world-setting.md`가 범위로만 정한 값은 아래로 시작한다. 모두 데이터 에셋이나 상수 한 곳에서 바꿀 수 있어야 한다.

| 항목 | 값 | 근거 |
|---|---|---|
| 흘려내기 감쇠 | 받는 세기 × 0.5 | 문서 범위 40~60%의 가운데 |
| 반동 경직 시간 | 4초 | 문서 범위 3~5초의 가운데 |
| 반동 후 출력 감소 | P × 0.5, 30초 | "일정 시간 출력이 떨어진다" |
| 체열 70% 초과 시 스태미나 회복 | × 0.5 | "느려진다" |
| 무기 내열 한계 (하급/표준/상급/오러 검/명검) | 20 / 40 / 80 / 160 / 320 | 매우 낮음~매우 높음을 두 배씩 |
| 오러 검 실효 σ, 명검 실효 σ | 0.5, 0.7 | 문서 범위의 가운데 |
| 갑옷 피해 배율 (매우 강함/강함/보통/약함) | 0.15 / 0.35 / 0.6 / 0.85 | 받는 피해에 곱함 |
| 갑옷 오러 관통 기준 A (누비/사슬/판금/마수 비늘) | 0 / 3 / 12 / 12 | 발현 최소치(P 15, η 0.4)와 응축 최소치(P 40, η 0.6)에 오러 검 σ 0.5를 곱한 값 |
| 경지 최소 능력치 | 각성 C≥100, P≥5 / 발현 C≥300, P≥15, η≥0.4 / 응축 C≥800, P≥40, η≥0.6 / 소드마스터 C≥2000, P≥100, η≥0.85 | 문서 표의 하한 |
| 각성 신체 강화 | 근력·반응 × 1.3 | 문서 "최대 +30%" |

## Review Focus

1. **프레임 끊김(아주 큰 DeltaTime):** 로딩 직후 DeltaTime이 2~3초로 튀어도 마나·스태미나가 음수나 최대치 초과가 되지 않고, 체열이 한 번에 한계를 건너뛰어 반동을 두 번 일으키지 않아야 한다. → Task 4 테스트 `BodyState.LargeDeltaClamps`
2. **방어 쪽 오러가 0일 때의 충돌:** 무명(A=0)이 오러 공격을 막을 때 0으로 나누지 않고 "방어 뚫림"이 나와야 한다. 둘 다 0이면 일반 막기다. → Task 2 테스트 `ManaMath.ClashZeroDefense`
3. **스태미나가 0일 때 행동:** 스태미나가 바닥나면 공격·막기·대시를 시작할 수 없고, 스태미나는 0 아래로 내려가지 않는다. → Task 7 테스트 `Combat.NoStaminaNoAction`
4. **부러진 무기:** 부러진 검으로는 막기가 항상 실패하고, 내구도는 0 아래로 내려가지 않으며, 부러짐 이벤트는 한 번만 발생한다. → Task 3 테스트 `WeaponState.BrokenStaysBroken`
5. **대각선이거나 아주 작은 마우스 움직임:** 데드존 안의 움직임은 직전 방향을 유지하고, 정확히 대각선이면 좌우 방향이 우선한다. → Task 6 테스트 `Direction.DiagonalAndDeadzone`

---

### Task 1: 개발 환경과 프로젝트 기반

**Files:**
- Create: `MedievalGame.uproject`, `Source/MedievalGame/**` (1인칭 C++ 템플릿이 생성)
- Create: `.gitignore`, `.gitattributes`
- Create: `Scripts/build.sh`, `Scripts/test.sh`
- Test: `Source/MedievalGame/Tests/MGSmokeTest.cpp`

**Interfaces:**
- Produces: `Scripts/build.sh` (에디터 타깃 빌드, 실패 시 0이 아닌 종료 코드), `Scripts/test.sh [필터]` (자동화 테스트 실행, 기본 필터 `MedievalGame`, 실패 시 0이 아닌 종료 코드). 이후 모든 Task가 이 두 스크립트를 쓴다.

- [ ] **Step 1: [사용자] Xcode 설치**

App Store에서 Xcode를 설치하되, Global Constraints의 버전을 지킨다. 설치 후 터미널에서 확인:
Run: `xcodebuild -version`
Expected: `Xcode 26.1` 계열 (26.4가 아님)

- [ ] **Step 2: [사용자] Epic Games Launcher와 Unreal Engine 5.8 설치**

Launcher → Unreal Engine → 라이브러리 → 엔진 버전 + → 5.8 설치.
Run: `ls "/Users/Shared/Epic Games/UE_5.8/Engine/Binaries/Mac"`
Expected: `UnrealEditor.app`이 보임

- [ ] **Step 3: [사용자] 1인칭 C++ 템플릿으로 프로젝트 생성**

Launcher에서 5.8 실행 → 게임 → **First Person** → 프로젝트 기본값 **C++**, 시작용 콘텐츠 **끔**, 레이트레이싱 끔 → 위치 `~/Documents/UEProjects`, 이름 `MedievalGame` → 만들기. 에디터가 열리면 닫는다.

- [ ] **Step 4: 생성된 프로젝트를 저장소 루트로 옮기기**

`~/Documents/UEProjects/MedievalGame`의 내용(`.uproject`, `Source`, `Config`, `Content`)을 저장소 루트로 옮긴다. `Binaries`, `Intermediate`, `Saved`, `DerivedDataCache`는 옮기지 않는다.

- [ ] **Step 5: `.gitignore`, `.gitattributes`, Git LFS 설정**

`.gitignore`: `Binaries/`, `Intermediate/`, `Saved/`, `DerivedDataCache/`, `*.xcworkspace`, `.DS_Store`.
`.gitattributes`: `*.uasset`, `*.umap`을 `filter=lfs diff=lfs merge=lfs -text`로.
Run: `git lfs version` (없으면 [사용자]에게 `brew install git-lfs` 또는 git-lfs.com 설치본 안내) → `git lfs install`
Expected: `Git LFS initialized.`

- [ ] **Step 6: `Scripts/build.sh`, `Scripts/test.sh` 작성**

`build.sh`: `"$UE_ROOT/Engine/Build/BatchFiles/Mac/Build.sh" MedievalGameEditor Mac Development -Project="$REPO/MedievalGame.uproject" -WaitMutex`
`test.sh`: `"$UE_ROOT/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$REPO/MedievalGame.uproject" -ExecCmds="Automation RunTests ${1:-MedievalGame}; Quit" -unattended -nopause -nosplash -NullRHI -stdout -log`. 로그에서 `Test Completed. Result={Fail}`가 하나라도 있거나 실행된 테스트가 0개면 종료 코드 1.
`UE_ROOT` 기본값은 `/Users/Shared/Epic Games/UE_5.8`, 환경 변수로 덮어쓸 수 있다.

- [ ] **Step 7: 실패하는 스모크 테스트 작성**

`MGSmokeTest.cpp`에 `IMPLEMENT_SIMPLE_AUTOMATION_TEST(FMGSmokeTest, "MedievalGame.Smoke", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)`, 본문은 `TestTrue("smoke", false)`. 파일 전체를 `#if WITH_DEV_AUTOMATION_TESTS`로 감싼다.

- [ ] **Step 8: 빌드하고 실패 확인**

Run: `Scripts/build.sh && Scripts/test.sh MedievalGame.Smoke`
Expected: 빌드 성공, 테스트 `Result={Fail}`, 종료 코드 1

- [ ] **Step 9: 테스트를 `TestTrue("smoke", true)`로 고치고 통과 확인**

Run: `Scripts/build.sh && Scripts/test.sh MedievalGame.Smoke`
Expected: `Result={Success}`, 종료 코드 0

- [ ] **Step 10: 렌더링 설정**

`Config/DefaultEngine.ini`에서 나나이트 지원, 루멘 GI·반사(소프트웨어 레이 트레이싱), 가상 섀도 맵, TSR 안티에일리어싱을 켠다. 레이 트레이싱(하드웨어)은 끈다.
[사용자] 에디터를 열어 템플릿 맵에서 플레이(▶)해서 1인칭 이동이 되는지 확인한다.

- [ ] **Step 11: 커밋**

```bash
git add .gitignore .gitattributes MedievalGame.uproject Source Config Content Scripts
git commit -m "UE 5.8 1인칭 C++ 프로젝트 기반, 빌드·테스트 스크립트"
```

---

### Task 2: 마나 계산 코어

**Files:**
- Create: `Source/MedievalGame/Mana/MGManaTypes.h`
- Create: `Source/MedievalGame/Mana/MGManaMath.h`, `MGManaMath.cpp`
- Test: `Source/MedievalGame/Tests/MGManaMathTest.cpp`

**Interfaces:**
- Produces:
  - `enum class EMGManaRank : uint8 { Nameless, Awakened, Manifest, Condensed, SwordMaster }` (무명, 각성, 발현, 응축, 소드마스터)
  - `enum class EMGBreathState : uint8 { Combat, Walking, Still, Meditation }`
  - `USTRUCT() FMGManaStats { float Capacity; float Output; float BaseRegen; float Control; float MaxBodyHeat; }`
  - `enum class EMGClashOutcome : uint8 { Repelled, PushedBack, GuardBroken }` (막아냄·공격자 튕김 / 밀려남 / 방어 뚫림)
  - `namespace MGManaMath`:
    - `float BreathMultiplier(EMGBreathState)` → 0.3 / 0.7 / 1.0 / 2.0
    - `float RegenRate(float BaseRegen, float AmbientDensity, EMGBreathState)`
    - `float AuraIntensity(float UsedOutput, float Control, float Conductivity)`
    - `float BodyHeatPerSecond(float UsedOutput, float Control)`
    - `float WeaponHeatPerSecond(float FlowedMana, float Conductivity)`
    - `float DeflectedIntensity(float Incoming)` → `Incoming * 0.5`
    - `EMGClashOutcome ResolveClash(float AttackA, float DefenseA)`

- [ ] **Step 1: 실패하는 테스트 작성**

테스트 이름과 단언 (오차 1e-4):
- `MedievalGame.ManaMath.Regen`: `RegenRate(10, 2.5, Meditation) == 50`, `RegenRate(10, 0.2, Combat) == 0.6`, `RegenRate(10, 1.0, Walking) == 7`
- `MedievalGame.ManaMath.Aura`: `AuraIntensity(40, 0.6, 0.5) == 12`, `AuraIntensity(15, 0.4, 0.15) == 0.9`
- `MedievalGame.ManaMath.Heat`: `BodyHeatPerSecond(40, 0.6) == 16`, `WeaponHeatPerSecond(20, 0.15) == 17`, `WeaponHeatPerSecond(20, 1.0) == 0`
- `MedievalGame.ManaMath.Clash`: `ResolveClash(10, 10) == Repelled`, `ResolveClash(11.9, 10) == PushedBack`, `ResolveClash(12, 10) == PushedBack`, `ResolveClash(12.1, 10) == GuardBroken`
- `MedievalGame.ManaMath.ClashZeroDefense`: `ResolveClash(0, 0) == Repelled`, `ResolveClash(0.1, 0) == GuardBroken`
- `MedievalGame.ManaMath.Deflect`: `DeflectedIntensity(20) == 10`

- [ ] **Step 2: 빌드 후 실패 확인**

Run: `Scripts/build.sh`
Expected: `MGManaMath.h`를 찾을 수 없어 컴파일 실패

- [ ] **Step 3: `MGManaTypes.h`와 `MGManaMath.h/.cpp` 구현**

`ResolveClash`: `Delta = AttackA - DefenseA`. `Delta <= 0`이면 `Repelled`. `DefenseA <= 0`이면 `GuardBroken`. `Delta / DefenseA <= 0.2`면 `PushedBack`, 아니면 `GuardBroken`.

- [ ] **Step 4: 통과 확인**

Run: `Scripts/build.sh && Scripts/test.sh MedievalGame.ManaMath`
Expected: 6개 테스트 모두 `Result={Success}`

- [ ] **Step 5: 커밋**

```bash
git add Source/MedievalGame/Mana Source/MedievalGame/Tests/MGManaMathTest.cpp
git commit -m "마나 계산 코어: 회복률, 오러 세기, 열, 충돌, 흘려내기"
```

---

### Task 3: 무기·갑옷 데이터와 무기 상태

**Files:**
- Create: `Source/MedievalGame/Equipment/MGWeaponData.h/.cpp`, `MGArmorData.h/.cpp`
- Create: `Source/MedievalGame/Equipment/MGWeaponState.h/.cpp`
- Test: `Source/MedievalGame/Tests/MGWeaponStateTest.cpp`

**Interfaces:**
- Consumes: `MGManaMath::WeaponHeatPerSecond`
- Produces:
  - `enum class EMGDamageType : uint8 { Slash, Pierce, Blunt }`
  - `UMGWeaponData : UPrimaryDataAsset { FText DisplayName; float Conductivity; float HeatLimit; float MaxDurability; float Hardness; float WeightKg; EMGDamageType DamageType; float BaseDamage; float LightImpact; float HeavyImpact; float LightStaminaCost; float HeavyStaminaCost; float BlockStaminaCost; }`
  - `UMGArmorData : UPrimaryDataAsset { FText DisplayName; float WeightKg; float SlashMultiplier; float PierceMultiplier; float BluntMultiplier; float AuraThreshold; }`
  - `USTRUCT() FMGWeaponState { float Durability; float Heat; bool bBroken; }` 와 멤버 함수:
    - `static FMGWeaponState MakeFrom(const UMGWeaponData&)`
    - `bool ApplyBlockImpact(float Impact, const UMGWeaponData&)` → 이번 호출로 처음 부러졌으면 `true`
    - `bool ApplyManaFlow(float FlowedManaPerSec, float DeltaSeconds, const UMGWeaponData&)` → 이번 호출로 처음 부러졌으면 `true`
    - `void Cool(float DeltaSeconds, float CoolRatePerSec)`

- [ ] **Step 1: 실패하는 테스트 작성**

테스트용 무기는 `NewObject<UMGWeaponData>()`로 만들고 값을 직접 넣는다. 하급 철검: `Conductivity 0.15, HeatLimit 20, MaxDurability 60, Hardness 1.0, HeavyImpact 25, LightImpact 10`.
- `MedievalGame.WeaponState.BlockWear`: 내구도 감소 = `Impact / Hardness`. 무명 가벼운 공격(10) 5회 막기 후 `Durability == 10`, `bBroken == false`
- `MedievalGame.WeaponState.AwakenedHeavyBreaksIronSword`: 각성 강타(25 × 1.3 = 32.5) 1회 후 안 부러짐, 2회째에 `ApplyBlockImpact`가 `true`, `bBroken == true` (1막 강가 장면의 규칙)
- `MedievalGame.WeaponState.Overheat`: `ApplyManaFlow(20, 1.0)`로 Heat 17. 한 번 더 호출하면 Heat가 한계 20을 넘고, 넘은 만큼(14) 내구도가 깎인다
- `MedievalGame.WeaponState.BrokenStaysBroken`: 부러진 뒤 `ApplyBlockImpact(100)`은 `false`를 반환하고 `Durability == 0` 유지

- [ ] **Step 2: 빌드 후 실패 확인**

Run: `Scripts/build.sh`
Expected: `MGWeaponState.h` 없음으로 컴파일 실패

- [ ] **Step 3: 데이터 에셋 두 개와 `FMGWeaponState` 구현**

과열 규칙: 열이 `HeatLimit`을 넘은 만큼 그 프레임에 내구도를 깎고, 열은 `HeatLimit`에 묶는다. 내구도가 0 이하가 되면 0으로 두고 `bBroken = true`.

- [ ] **Step 4: 통과 확인**

Run: `Scripts/build.sh && Scripts/test.sh MedievalGame.WeaponState`
Expected: 4개 모두 Success

- [ ] **Step 5: [사용자 또는 unreal-mcp] 데이터 에셋 만들기**

`/Game/MG/Data/Weapons/`에 `DA_Weapon_IronSword`(하급 철검: 위 테스트 값, BaseDamage 20, 스태미나 비용 가벼움 8 / 강타 18 / 막기 6), `DA_Weapon_SoldierSword`(표준: σ 0.18, HeatLimit 40, MaxDurability 120, Hardness 1.5).
`/Game/MG/Data/Armor/`에 `DA_Armor_Gambeson`(0.85 / 0.85 / 0.6, 관통 0), `DA_Armor_Mail`(0.35 / 0.85 / 0.85, 관통 3).

- [ ] **Step 6: 커밋**

```bash
git add Source/MedievalGame/Equipment Source/MedievalGame/Tests/MGWeaponStateTest.cpp Content/MG/Data
git commit -m "무기·갑옷 데이터 에셋, 무기 열·내구도·파손"
```

---

### Task 4: 몸 상태 (마나, 체열, 스태미나, 반동)

**Files:**
- Create: `Source/MedievalGame/Body/MGBodyState.h/.cpp`
- Create: `Source/MedievalGame/Body/MGBodyStateComponent.h/.cpp`
- Test: `Source/MedievalGame/Tests/MGBodyStateTest.cpp`

**Interfaces:**
- Consumes: `FMGManaStats`, `EMGBreathState`, `MGManaMath::RegenRate`, `MGManaMath::BodyHeatPerSecond`
- Produces:
  - `USTRUCT() FMGBodyState { float Mana; float BodyHeat; float Stamina; float MaxStamina; float BacklashRemaining; float OutputPenaltyRemaining; }`
  - `struct FMGBodyTickInput { float DeltaSeconds; float RequestedOutput; float AmbientDensity; EMGBreathState Breath; float StaminaRegenPerSec; float HeatDissipationPerSec; }`
  - `struct FMGBodyTickResult { float GrantedOutput; bool bBacklashStarted; }`
  - `FMGBodyTickResult FMGBodyState::Tick(const FMGManaStats&, const FMGBodyTickInput&)`
  - `bool FMGBodyState::TrySpendStamina(float Cost)`
  - `bool FMGBodyState::IsInBacklash() const`, `bool FMGBodyState::IsOverheated(const FMGManaStats&) const` (체열 > 70%)
  - `UMGBodyStateComponent : UActorComponent` — `FMGBodyState State`, `FMGManaStats Stats`, `float AmbientDensity`, `EMGBreathState Breath`, `float RequestedOutput`, 델리게이트 `OnBacklash`. `TickInterval = 0.1`

- [ ] **Step 1: 실패하는 테스트 작성**

공통 스탯: `Capacity 300, Output 15, BaseRegen 5, Control 0.4, MaxBodyHeat 100`. 공통 입력: `MaxStamina 100, StaminaRegenPerSec 10, HeatDissipationPerSec 0`. 회복을 보지 않는 테스트는 `AmbientDensity 0`.
- `MedievalGame.BodyState.RegenRespectsBreath`: Mana 0, 출력 요청 0, 밀도 1.0, Still, dt 1 → Mana 5. Combat이면 1.5
- `MedievalGame.BodyState.OutputCapsAndHeats`: Mana 300에서 출력 요청 100, dt 1 → `GrantedOutput == 15` (P 상한), Mana 285, BodyHeat 9 (15 × 0.6)
- `MedievalGame.BodyState.NoManaNoOutput`: Mana 3, 출력 요청 15, dt 1 → `GrantedOutput == 3`, Mana 0
- `MedievalGame.BodyState.OverheatSlowsStamina`: BodyHeat 71이면 스태미나 회복이 0.5배
- `MedievalGame.BodyState.Backlash`: BodyHeat 99에서 체열이 100을 넘는 틱 → `bBacklashStarted == true`, `BacklashRemaining == 4`, `OutputPenaltyRemaining == 30`. 반동 중 `GrantedOutput == 0`. 반동이 끝난 뒤 30초 동안 출력 상한은 P × 0.5
- `MedievalGame.BodyState.LargeDeltaClamps`: dt 3.0, 출력 요청 100 → Mana ≥ 0, Mana ≤ Capacity, Stamina는 0~MaxStamina 범위, 반동은 한 번만 시작
- `MedievalGame.BodyState.StaminaSpend`: Stamina 5에서 `TrySpendStamina(8)` → `false`, Stamina 5 유지

- [ ] **Step 2: 빌드 후 실패 확인**

Run: `Scripts/build.sh`
Expected: `MGBodyState.h` 없음으로 실패

- [ ] **Step 3: `FMGBodyState::Tick`과 컴포넌트 구현**

순서: 반동·패널티 시간 감소 → 출력 허용량 계산(반동이면 0, 패널티 중이면 P × 0.5, 그리고 남은 마나/dt를 넘지 않음) → 마나 소비 → 체열 증가 → 반동 판정(체열이 처음으로 MaxBodyHeat를 넘으면 시작, 체열을 MaxBodyHeat로 묶음) → 체열 방출 → 마나 회복 → 스태미나 회복(과열 시 0.5배) → 모든 값 범위로 묶기.

- [ ] **Step 4: 통과 확인**

Run: `Scripts/build.sh && Scripts/test.sh MedievalGame.BodyState`
Expected: 7개 모두 Success

- [ ] **Step 5: 커밋**

```bash
git add Source/MedievalGame/Body Source/MedievalGame/Tests/MGBodyStateTest.cpp
git commit -m "몸 상태: 마나 회복·소비, 체열, 스태미나, 반동"
```

---

### Task 5: 경지 해금 (수련량 + 해금 조건)

**Files:**
- Create: `Source/MedievalGame/Progression/MGRankData.h/.cpp`
- Create: `Source/MedievalGame/Progression/MGProgressionComponent.h/.cpp`
- Test: `Source/MedievalGame/Tests/MGProgressionTest.cpp`

**Interfaces:**
- Consumes: `EMGManaRank`, `FMGManaStats`
- Produces:
  - `enum class EMGStat : uint8 { Capacity, Output, Control }`
  - `USTRUCT() FMGRankRequirement { EMGManaRank Rank; float MinCapacity; float MinOutput; float MinControl; FGameplayTagContainer RequiredConditions; float StrengthMultiplier; }`
  - `UMGRankData : UPrimaryDataAsset { TArray<FMGRankRequirement> Ranks; float CapacityPerTraining; float OutputPerTraining; float ControlPerTraining; }`
  - `UMGProgressionComponent : UActorComponent`:
    - `void AddTraining(EMGStat Stat, float Amount)` — 해당 능력치를 `Amount × PerTraining`만큼 올림. Control은 1.0을 넘지 않음
    - `void MarkConditionMet(FGameplayTag Condition)`
    - `bool CanUnlock(EMGManaRank Rank) const` — 바로 다음 경지이고, 최소 능력치와 조건을 모두 충족
    - `bool TryUnlock(EMGManaRank Rank)` — 플레이어가 직접 누르는 해금. 성공하면 `CurrentRank` 갱신, `OnRankUnlocked` 방송
    - `EMGManaRank CurrentRank`, `FMGManaStats Stats`
- 게임플레이 태그 모듈(`GameplayTags`)을 `MedievalGame.Build.cs` 의존성에 추가

- [ ] **Step 1: 실패하는 테스트 작성**

테스트 데이터: 각성 요구 `C 100, P 5, 조건 Unlock.Awakened.NearDeathBreath`, PerTraining 각 1.0.
- `MedievalGame.Progression.TrainingRaisesStats`: `AddTraining(Capacity, 50)` → Capacity 50
- `MedievalGame.Progression.NeedsStatsAndConditions`: C 100, P 5인데 조건 없음 → `CanUnlock(Awakened) == false`. 조건 표시 후 `true`
- `MedievalGame.Progression.PlayerChoosesWhen`: 조건과 능력치를 다 채워도 `TryUnlock`을 부르기 전에는 `CurrentRank == Nameless`
- `MedievalGame.Progression.NoSkipping`: 무명 상태에서 `CanUnlock(Manifest) == false`
- `MedievalGame.Progression.ControlCapped`: Control 0.95에서 `AddTraining(Control, 1)` → 1.0

- [ ] **Step 2: 빌드 후 실패 확인**

Run: `Scripts/build.sh`
Expected: `MGProgressionComponent.h` 없음으로 실패

- [ ] **Step 3: 구현**

해금 조건 태그의 구체적인 내용은 제작하면서 정한다(사용자 결정). 이번 계획에서는 테스트와 훈련장용 태그 하나(`Unlock.Awakened.NearDeathBreath`)만 `Config/DefaultGameplayTags.ini`에 등록한다.

- [ ] **Step 4: 통과 확인**

Run: `Scripts/build.sh && Scripts/test.sh MedievalGame.Progression`
Expected: 5개 모두 Success

- [ ] **Step 5: [사용자 또는 unreal-mcp] `DA_RankTable` 만들기**

`/Game/MG/Data/DA_RankTable`에 Claude가 정한 수치 표의 경지 최소 능력치를 넣는다. 각성 `StrengthMultiplier 1.3`, 나머지 경지는 1.3 (세부 수치는 제작 중 조정).

- [ ] **Step 6: 커밋**

```bash
git add Source/MedievalGame/Progression Source/MedievalGame/Tests/MGProgressionTest.cpp Source/MedievalGame/MedievalGame.Build.cs Config/DefaultGameplayTags.ini Content/MG/Data/DA_RankTable.uasset
git commit -m "경지 해금: 수련량과 해금 조건, 플레이어가 직접 해금"
```

---

### Task 6: 방향 판정과 피격 판정

**Files:**
- Create: `Source/MedievalGame/Combat/MGCombatTypes.h`
- Create: `Source/MedievalGame/Combat/MGDirectionResolver.h/.cpp`
- Create: `Source/MedievalGame/Combat/MGHitResolver.h/.cpp`
- Test: `Source/MedievalGame/Tests/MGDirectionTest.cpp`, `MGHitResolverTest.cpp`

**Interfaces:**
- Consumes: `MGManaMath::ResolveClash`, `MGManaMath::DeflectedIntensity`, `UMGWeaponData`, `UMGArmorData`, `EMGClashOutcome`
- Produces:
  - `enum class EMGSwingDirection : uint8 { Up, Down, Left, Right }`
  - `enum class EMGAttackKind : uint8 { Light, Heavy }`
  - `enum class EMGDefense : uint8 { None, Block, Deflect }`
  - `EMGSwingDirection MGDirection::FromMouseDelta(FVector2D Delta, float DeadZone, EMGSwingDirection Previous)`
  - `USTRUCT() FMGHitInput { EMGSwingDirection AttackDir; EMGAttackKind Kind; float AttackAura; float StrengthMultiplier; const UMGWeaponData* AttackerWeapon; EMGDefense Defense; EMGSwingDirection DefenseDir; float DefenseAura; bool bDefenderWeaponBroken; const UMGArmorData* DefenderArmor; }`
  - `USTRUCT() FMGHitResult { bool bHitLanded; float Damage; float ImpactOnDefenderWeapon; EMGClashOutcome Clash; bool bAttackerRecoils; bool bDefenderStaggered; }`
  - `FMGHitResult MGHit::Resolve(const FMGHitInput&)`

- [ ] **Step 1: 실패하는 테스트 작성**

- `MedievalGame.Direction.Basic`: `(0, 10)` → Up, `(0, -10)` → Down, `(-10, 2)` → Left, `(10, -2)` → Right (마우스 Y 위가 양수)
- `MedievalGame.Direction.DiagonalAndDeadzone`: `(5, 5)` → Right, `(-5, 5)` → Left, 데드존 3에서 `(1, 1)` → Previous 유지
- `MedievalGame.Hit.WrongDirectionLands`: 공격 Up, 막기 Left → `bHitLanded == true`
- `MedievalGame.Hit.RightDirectionBlocks`: 공격 Up·Heavy, StrengthMultiplier 1.3, 막기 Up, 오러 둘 다 0 → `bHitLanded == false`, `Clash == Repelled`, `ImpactOnDefenderWeapon == HeavyImpact × StrengthMultiplier`
- `MedievalGame.Hit.BrokenWeaponCannotBlock`: 방향이 맞아도 `bDefenderWeaponBroken`이면 명중
- `MedievalGame.Hit.AuraBreaksGuard`: 공격 오러 3, 방어 오러 0, 방향 일치 → `Clash == GuardBroken`, `bDefenderStaggered == true`
- `MedievalGame.Hit.DeflectHalvesAura`: 공격 오러 12, 방어 오러 6, Deflect → 받는 세기 6으로 `Clash == Repelled`
- `MedievalGame.Hit.ArmorAndAuraThreshold`: 사슬갑옷(베기 0.35, 관통 3)에 기본 피해 20 베기 Light 명중, StrengthMultiplier 1.0: 오러 0이면 `Damage == 7`, 오러 3이면 배율 1.0으로 `Damage == 20`

- [ ] **Step 2: 빌드 후 실패 확인**

Run: `Scripts/build.sh`
Expected: `MGCombatTypes.h` 없음으로 실패

- [ ] **Step 3: 구현**

`FromMouseDelta`: 길이가 데드존 이하이면 Previous. `|X| >= |Y|`이면 좌우, 아니면 상하.
`Resolve`: Defense가 None이거나, 방향이 다르거나, 방어 무기가 부러졌으면 명중. 그 외에는 Deflect면 공격 오러에 `DeflectedIntensity`를 적용한 뒤 `ResolveClash`. GuardBroken이면 명중 처리와 함께 `bDefenderStaggered`. 명중 피해 = `BaseDamage × StrengthMultiplier × (공격 오러 >= AuraThreshold이고 오러 > 0 ? 1.0 : 갑옷 배율)` (강타는 × 1.5).

- [ ] **Step 4: 통과 확인**

Run: `Scripts/build.sh && Scripts/test.sh MedievalGame.Direction && Scripts/test.sh MedievalGame.Hit`
Expected: 8개 모두 Success

- [ ] **Step 5: 커밋**

```bash
git add Source/MedievalGame/Combat/MGCombatTypes.h Source/MedievalGame/Combat/MGDirectionResolver.* Source/MedievalGame/Combat/MGHitResolver.* Source/MedievalGame/Tests/MGDirectionTest.cpp Source/MedievalGame/Tests/MGHitResolverTest.cpp
git commit -m "방향 판정과 피격 판정: 막기, 흘려내기, 오러 충돌, 갑옷"
```

---

### Task 7: 전투 컴포넌트 (상태 기계)

**Files:**
- Create: `Source/MedievalGame/Combat/MGCombatComponent.h/.cpp`
- Test: `Source/MedievalGame/Tests/MGCombatComponentTest.cpp`

**Interfaces:**
- Consumes: `UMGBodyStateComponent`, `FMGWeaponState`, `UMGWeaponData`, `MGHit::Resolve`, `EMGSwingDirection`, `EMGAttackKind`, `EMGDefense`
- Produces:
  - `enum class EMGCombatState : uint8 { Idle, WindUp, Swing, Recover, Blocking, Staggered, Backlash }`
  - `UMGCombatComponent : UActorComponent`:
    - `bool StartAttack(EMGSwingDirection Dir, EMGAttackKind Kind)`
    - `bool StartBlock(EMGSwingDirection Dir, bool bDeflect)`, `void StopBlock()`
    - `FMGHitResult ReceiveAttack(const FMGHitInput& Incoming)` — 자신의 방어 상태를 채워 `MGHit::Resolve` 호출, 무기에 충격 적용, 경직·파손 처리
    - `EMGCombatState GetState() const`, `EMGSwingDirection GetCurrentDirection() const`
    - `UMGWeaponData* Weapon`, `FMGWeaponState WeaponState`, `UMGArmorData* Armor`
    - 델리게이트 `OnWeaponBroken`, `OnStaggered`, `OnAttackTelegraph(EMGSwingDirection, EMGAttackKind)`
    - 타이밍 상수(데이터 에셋 `UMGWeaponData`에 추가): `WindUpSeconds`, `SwingSeconds`, `RecoverSeconds`, `StaggerSeconds`
- 상태 전이는 `AdvanceTime(float DeltaSeconds)` 하나로 진행해 테스트에서 시간을 직접 흘릴 수 있게 한다. `TickComponent`는 `AdvanceTime`만 호출하고, Idle일 때는 틱을 끈다

- [ ] **Step 1: 실패하는 테스트 작성**

테스트는 `NewObject`로 컴포넌트를 만들고(`RegisterComponent` 없이) `AdvanceTime`으로 시간을 흘린다.
- `MedievalGame.Combat.AttackSequence`: `StartAttack(Up, Heavy)` → WindUp, WindUp 시간 경과 → Swing, Swing 경과 → Recover → Idle. 시작 시 `OnAttackTelegraph(Up, Heavy)` 1회
- `MedievalGame.Combat.NoStaminaNoAction`: 스태미나 5, 강타 비용 18 → `StartAttack == false`, `StartBlock == false`, 스태미나 5 유지
- `MedievalGame.Combat.CannotActWhileStaggered`: Staggered 중 `StartAttack == false`
- `MedievalGame.Combat.BacklashLocksActions`: 몸 상태가 반동이면 상태 Backlash, 모든 행동 거부
- `MedievalGame.Combat.SwordBreaksOnSecondHeavyBlock`: 하급 철검으로 Up 막기, 각성 강타(StrengthMultiplier 1.3) 두 번 받기 → 두 번째에 `OnWeaponBroken` 1회, 이후 같은 공격은 명중

- [ ] **Step 2: 빌드 후 실패 확인**

Run: `Scripts/build.sh`
Expected: `MGCombatComponent.h` 없음으로 실패

- [ ] **Step 3: 구현**

막기는 시작할 때 `BlockStaminaCost`를 쓰고, 막을 때마다 같은 비용을 한 번 더 쓴다. `PushedBack`이면 비용 × 2.

- [ ] **Step 4: 통과 확인**

Run: `Scripts/build.sh && Scripts/test.sh MedievalGame.Combat`
Expected: 5개 모두 Success

- [ ] **Step 5: 커밋**

```bash
git add Source/MedievalGame/Combat/MGCombatComponent.* Source/MedievalGame/Equipment/MGWeaponData.* Source/MedievalGame/Tests/MGCombatComponentTest.cpp
git commit -m "전투 컴포넌트: 공격·막기·경직·반동 상태 기계"
```

---

### Task 8: 1인칭 플레이어

**Files:**
- Create: `Source/MedievalGame/Player/MGPlayerCharacter.h/.cpp`
- Create: `Source/MedievalGame/Player/MGPlayerHUDWidget.h/.cpp` (숨소리·시야 흐림 연결용 최소 위젯)
- Create: `Content/MG/Input/` (입력 액션, 매핑 컨텍스트)
- Test: `Source/MedievalGame/Tests/MGPlayerCharacterTest.cpp`

**Interfaces:**
- Consumes: `UMGCombatComponent`, `UMGBodyStateComponent`, `UMGProgressionComponent`, `MGDirection::FromMouseDelta`
- Produces: `AMGPlayerCharacter : ACharacter` — 세 컴포넌트를 소유. 입력: 이동, 시점, 질주(Breath = Combat), 대시(짧은 순간이동형 이동, 스태미나 소모), 공격(왼쪽 버튼: 짧게 약공격, 길게 강타), 막기(오른쪽 버튼), 흘려내기(막기 + Shift). 공격·막기 방향은 버튼을 누르기 직전 0.15초 동안의 마우스 누적 이동량으로 정한다. `UMGBodyStateComponent`의 체열 비율을 HUD 위젯에 넘긴다(70% 초과 시 화면 가장자리 흐림).

- [ ] **Step 1: 실패하는 테스트 작성**

- `MedievalGame.Player.HasCoreComponents`: `GetDefault<AMGPlayerCharacter>()`의 CDO에 전투·몸 상태·경지 컴포넌트가 모두 있음
- `MedievalGame.Player.DirectionWindow`: `AMGPlayerCharacter::AccumulateLook(FVector2D, float Time)`와 `GetSwingDirection(float Now)`를 테스트 가능한 공개 함수로 둔다. 0.2초 전에 오른쪽 이동, 0.05초 전에 위쪽 이동이면 Up (0.15초 창 밖의 입력은 무시)

- [ ] **Step 2: 빌드 후 실패 확인**

Run: `Scripts/build.sh`
Expected: `MGPlayerCharacter.h` 없음으로 실패

- [ ] **Step 3: 구현**

1인칭 팔과 카메라는 템플릿 캐릭터의 팔 메시와 카메라 배치를 재사용한다. 템플릿의 총 관련 클래스는 이 계획에서 쓰지 않는다. 방향 표시(화면 중앙의 작은 방향 표식)는 텍스트 없이 아이콘만 쓴다.
타격감(설계 문서 8.1): 명중·막힘 순간 히트스톱 0.06초(`UGameplayStatics::SetGlobalTimeDilation`이 아니라 두 캐릭터의 `CustomTimeDilation`), 카메라 셰이크(`UCameraShakeBase` 에셋 `CS_MG_Hit`), 타격음(`SoundCue` 자리만 만들고 소리는 무료 에셋으로 채움).

- [ ] **Step 4: 통과 확인**

Run: `Scripts/build.sh && Scripts/test.sh MedievalGame.Player`
Expected: 2개 모두 Success

- [ ] **Step 5: [사용자] 직접 플레이 확인**

GameMode의 기본 폰을 `BP_MGPlayerCharacter`(`AMGPlayerCharacter` 상속 블루프린트, 철검 데이터 지정)로 바꾸고 플레이. 확인 항목: 마우스를 위로 움직이고 클릭하면 위에서 내려베기, 오른쪽 버튼으로 막기, 스태미나가 떨어지면 공격이 안 나감, 대시가 어지럽지 않음, 허수아비를 베면 짧게 멈칫하고 화면이 살짝 흔들림.

- [ ] **Step 6: 커밋**

```bash
git add Source/MedievalGame/Player Source/MedievalGame/Tests/MGPlayerCharacterTest.cpp Content/MG/Input Content/MG/Blueprints
git commit -m "1인칭 플레이어: 방향 입력, 공격·막기·흘려내기·대시"
```

---

### Task 9: 결투 상대 AI

**Files:**
- Create: `Source/MedievalGame/AI/MGDuelistBrain.h/.cpp` (순수 의사결정)
- Create: `Source/MedievalGame/AI/MGDuelistController.h/.cpp`, `MGDuelistCharacter.h/.cpp`
- Test: `Source/MedievalGame/Tests/MGDuelistBrainTest.cpp`

**Interfaces:**
- Consumes: `UMGCombatComponent`(상대의 `OnAttackTelegraph` 구독), `EMGCombatState`, `EMGSwingDirection`
- Produces:
  - `enum class EMGDuelAction : uint8 { Wait, Approach, Retreat, Attack, Block }`
  - `struct FMGDuelPerception { float Distance; EMGCombatState OpponentState; EMGSwingDirection OpponentTelegraphDir; bool bOpponentTelegraphing; float MyStaminaRatio; }`
  - `struct FMGDuelDecision { EMGDuelAction Action; EMGSwingDirection Direction; EMGAttackKind Kind; }`
  - `UMGDuelistBrain : UPrimaryDataAsset { float AttackRange; float ReactionChance; float PreferredHeavyRatio; FMGDuelDecision Decide(const FMGDuelPerception&, FRandomStream&) const; }`
  - `AMGDuelistCharacter : ACharacter` — 플레이어와 같은 세 컴포넌트를 가짐. `AMGDuelistController`가 0.2초마다 `Decide`를 불러 실행

- [ ] **Step 1: 실패하는 테스트 작성**

고정 시드 `FRandomStream(42)`.
- `MedievalGame.Duelist.BlocksTelegraphedDirection`: ReactionChance 1.0, 상대가 Left로 예고 중 → `Block`, `Direction == Left`
- `MedievalGame.Duelist.ApproachesWhenFar`: 거리 > AttackRange → `Approach`
- `MedievalGame.Duelist.PunishesRecovery`: 상대가 Recover 상태, 사거리 안 → `Attack`
- `MedievalGame.Duelist.RetreatsWhenExhausted`: 스태미나 비율 0.1 → `Retreat`
- `MedievalGame.Duelist.ReactionChanceZeroNeverBlocks`: ReactionChance 0.0이면 1000회 판단 중 Block 0회

- [ ] **Step 2: 빌드 후 실패 확인**

Run: `Scripts/build.sh`
Expected: `MGDuelistBrain.h` 없음으로 실패

- [ ] **Step 3: 구현**

공격 직전에는 반드시 `StartAttack`의 WindUp을 거쳐 플레이어가 예고 동작을 볼 수 있게 한다(설계 문서 8.1).

- [ ] **Step 4: 통과 확인**

Run: `Scripts/build.sh && Scripts/test.sh MedievalGame.Duelist`
Expected: 5개 모두 Success

- [ ] **Step 5: 커밋**

```bash
git add Source/MedievalGame/AI Source/MedievalGame/Tests/MGDuelistBrainTest.cpp
git commit -m "결투 상대 AI: 예고 방향 막기, 빈틈 공격, 거리 조절"
```

---

### Task 10: 훈련장 통합과 성능 측정

**Files:**
- Create: `Content/MG/Maps/L_TrainingGround.umap`
- Create: `Content/MG/Blueprints/BP_MGDuelist_Pursuer.uasset` (각성 추격자: 표준 검, 강타 비중 높음)
- Create: `docs/perf/2026-xx-xx-training-ground.md` (측정 기록)

**Interfaces:**
- Consumes: Task 1~9의 모든 클래스와 데이터 에셋

- [ ] **Step 1: [사용자 또는 unreal-mcp] 훈련장 맵 만들기**

평평한 흙 마당, 나무 울타리, 허수아비 2개, Megascans 바위·풀 몇 개(2K 텍스처). 루멘 GI가 켜진 해질녘 조명. 결투 상대 `BP_MGDuelist_Pursuer` 1명 배치. 플레이어는 하급 철검.

- [ ] **Step 2: [사용자] 1막 규칙 시나리오 확인**

플레이해서 확인: 추격자의 강타를 같은 방향으로 두 번 막으면 철검이 부러지고, 그 뒤 막기가 통하지 않는다. 다른 방향으로 막으면 맞는다. 체열은 무명이라 오르지 않는다.

- [ ] **Step 3: 성능 측정**

Run (Mac 터미널): `"$UE_ROOT/Engine/Binaries/Mac/UnrealEditor.app/Contents/MacOS/UnrealEditor" "$REPO/MedievalGame.uproject" /Game/MG/Maps/L_TrainingGround -game -windowed -ResX=1920 -ResY=1080 -trace=cpu,gpu,frame -statnamedevents`
[사용자] 60초 동안 결투한 뒤 종료. 생성된 `.utrace`를 Unreal Insights로 연다.
Expected: 평균 프레임 시간 16.6ms 이하(60fps). 넘으면 가장 비싼 항목 3개를 기록하고 고친 뒤 재측정.

- [ ] **Step 4: 측정 기록 작성**

`docs/perf/`에 평균·최악 프레임 시간, 메모리 사용량(활동 모니터 기준), 가장 비싼 항목 3개를 적는다.

- [ ] **Step 5: 전체 테스트 실행**

Run: `Scripts/build.sh && Scripts/test.sh MedievalGame`
Expected: 모든 테스트 Success, 실패 0

- [ ] **Step 6: 커밋**

```bash
git add Content/MG/Maps Content/MG/Blueprints docs/perf
git commit -m "훈련장: 1막 결투 규칙 통합, 첫 성능 측정"
```
