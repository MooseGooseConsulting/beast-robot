# Track dynamics for a small skid-steered tracked robot

As of 21 December 2026. Written while running `beast-lyrical`; `beast drive-test` and `drive_test.py`, named below, are that stack's tool, since removed.

Why a robot commanded to drive straight can curve, what can make one track
cover less ground than the other, and how track odometry, IMU and lidar
odometry should be combined. Every factual claim cites a primary source;
statements marked `[INFERENCE]` are reasoning applied to the generic
mechanism, not sourced claims about any particular robot.

## 1. Skid-steer kinematics: ICRs and slip

A skid-steer vehicle steers by driving the left and right tracks at
different speeds; unlike a differential-drive wheeled robot it has no
non-holonomic no-slip constraint, because sustained sideways scrub of the
contact patches is how it turns
([Wang et al. 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4481911/),
[Martinez et al. 2005](https://doi.org/10.1177/0278364905058239)).

For each track, the ground-plane motion can be described by an
instantaneous centre of rotation (ICR): the point about which that track's
contact patch instantaneously rotates. The body's ICR and the two track
ICRs lie on one line across the vehicle, so body motion is fully described
by the three ICR lateral coordinates plus the commanded track speeds
([Wang et al. 2015, §2.1](https://pmc.ncbi.nlm.nih.gov/articles/PMC4481911/)):

- Ideal (no-slip) case: $v_x=(v_l+v_r)/2$, $\omega_z=(v_r-v_l)/B$,
  where $B$ is the separation used by the controller
  ([ros2_control diff_drive_controller docs](https://control.ros.org/rolling/doc/ros2_controllers/diff_drive_controller/doc/userdoc.html)).
- With slip: each track's ground speed is $v'_i=(1-\alpha_i)v_i$, where
  $v_i$ is the encoder-reported track speed and $\alpha_i$ is that track's
  longitudinal slip ratio; then $v_x=(v'_l+v'_r)/2$ and
  $\dot\theta=(v'_r-v'_l)/(2d)$, with $2d$ the track separation, plus a
  lateral velocity $v_y=v_x\tan\beta$ from slip angle $\beta$
  ([Yamauchi et al. 2017, eqs. 1–7](https://link.springer.com/article/10.1186/s40648-017-0095-1)).
- ICR form of the same relation: $\omega_z=(v_r-v_l)/(y_l-y_r)$, i.e. the
  denominator is an *effective* separation set by where the track ICRs
  actually lie, not the tape-measure separation
  ([Wang et al. 2015, eqs. 8–11](https://pmc.ncbi.nlm.nih.gov/articles/PMC4481911/)).

Plain terms: the encoders report how fast the tracks *rotate*. The body
moves according to how fast the tracks move *over the ground*, and how
much sideways scrub each contact patch tolerates while doing so. Equal
encoder speeds therefore give zero yaw only if the two slip ratios are
also equal. Any left/right slip difference — different $\alpha$, different
ICR positions — curves the vehicle even with identical commanded track
speeds ([Yamauchi et al. 2017](https://link.springer.com/article/10.1186/s40648-017-0095-1),
[Wang et al. 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4481911/)).

Why the ICRs move: track–ground shear follows a shear-stress /
shear-displacement relation, $\tau=(c+p\tan\phi)(1-e^{-j/K})$, where $c$ is
cohesion, $p$ contact pressure, $\phi$ friction angle, $j$ local shear
displacement and $K$ shear deformation modulus; slip is the displacement
needed to generate the tractive force
([Yamauchi et al. 2017, eqs. 14–15](https://link.springer.com/article/10.1186/s40648-017-0095-1)).
Wong's general skid-steering theory likewise derives steady turning from
this shear relation over the whole contact patch, so normal-load
distribution, contact length and surface properties all enter the
resistance and the resulting ICR positions
([Wong & Chiang 2001](https://doi.org/10.1243/0954407011525683);
[Wong 2022, ch. 6](https://doi.org/10.1002/9781119719984.ch6)).

Experimental identification is the established approach: Martinez et al.
show track ICRs stay within a bounded region at moderate speeds, so a
small set of constant kinematic parameters fitted from measured motion
approximates a tracked robot well enough for dead reckoning and control
([Martinez et al. 2005](https://doi.org/10.1177/0278364905058239)).
Mandow et al. extended this to wheeled skid-steer robots, and Wang et al.
showed the fitted ICR coefficient still varies systematically with speed
and commanded path curvature, so one constant parameter set is an
approximation whose error grows in turns and at speed
([Mandow et al. 2007](https://doi.org/10.1109/IROS.2007.4399139);
[Wang et al. 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4481911/)).

## 2. What makes slip asymmetric, left vs right

| Candidate cause | Mechanism (sourced) | Observable signature | Test |
|---|---|---|---|
| Unequal track tension / sag | A slack belt sags on its unsupported top run and can run off the idler/sprocket or let the sprocket jump in the belt lugs ([Strickland Tracks, Rubber Track Operations Manual](https://www.stricklandtracks.com/userfiles/images/website_imgs/RTS%20Operations%20Manual-min.pdf)); a loose synchronous belt ratchets (jumps teeth) under load ([Gates preventive maintenance manual](https://www.gates.com/content/dam/documents-library/operating-manuals/preventive-maintenance-manual-en.pdf)) | `[INFERENCE]` Curve worsens under tractive load and in one travel direction; visible sag difference; possible clicks/stepwise loss | `[INFERENCE]` Measure top-run sag both sides; mark one pad per track and count pads past a floor line vs encoder counts |
| Belt stretch / worn drive lugs | Loss of tension lets "the sprocket jumping in the belt lugs" occur and the belt run off idler/sprocket ([Strickland](https://www.stricklandtracks.com/userfiles/images/website_imgs/RTS%20Operations%20Manual-min.pdf)); excessive pin/bushing play indicates a stretched track ([Hinowa undercarriage guide](https://www.hinowa.com/en/latest-news/how-to-properly-inspect-the-undercarriage-of-tracked-machines)) | `[INFERENCE]` Progressive worsening over time; loss grows with load/acceleration | `[INFERENCE]` Pad-count test under load vs lifted; inspect lug/tooth engagement |
| Centre-of-mass offset / road-wheel load distribution | Contact pressure $p$ enters the shear relation directly, and track position relative to the centre of gravity affects wear and turning behaviour ([Yamauchi et al. 2017](https://link.springer.com/article/10.1186/s40648-017-0095-1); [Strickland](https://www.stricklandtracks.com/userfiles/images/website_imgs/RTS%20Operations%20Manual-min.pdf)) | `[INFERENCE]` Similar curve per metre forward and reverse; changes when payload is moved/added | `[INFERENCE]` Weigh each side (two scales); repeat straight runs with ballast shifted across the centreline |
| Rolling resistance / bearing & roller drag difference | Turning resistance of a tracked vehicle on firm ground is set by track–ground shear and sliding over the whole contact patch ([Wong & Chiang 2001](https://doi.org/10.1243/0954407011525683)); a roller that turns with difficulty creates an abnormal friction point ([Hinowa](https://www.hinowa.com/en/latest-news/how-to-properly-inspect-the-undercarriage-of-tracked-machines)) | `[INFERENCE]` One side draws more motor current for the same encoder speed; drag felt when pushing/lifting that side | `[INFERENCE]` Lift each side in turn and compare breakaway/rolling drag by hand; compare motor current L vs R at equal encoder speed |
| Tread wear / contamination | Skid steering is energy-inefficient and wears tyres/treads faster because of continuous scrub ([Wang et al. 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4481911/)); surface properties ($c$, $\phi$, $K$) set the shear curve ([Yamauchi et al. 2017](https://link.springer.com/article/10.1186/s40648-017-0095-1)) | `[INFERENCE]` Curve changes after cleaning one track, or differs between surfaces; asymmetric visible tread wear | `[INFERENCE]` Clean both tracks, re-run; inspect/photograph tread on both sides |
| Floor friction unevenness (seams, dust, carpet vs hardwood) | The shear relation's $c$, $\phi$ and $K$ are terrain properties, so slip ratio for the same tractive force is surface-dependent ([Yamauchi et al. 2017](https://link.springer.com/article/10.1186/s40648-017-0095-1)) | `[INFERENCE]` Curve direction/magnitude changes with location or lane, not with travel direction | `[INFERENCE]` Repeat the same straight run in opposite lanes and after 180° turns on the same patch of floor |
| Motor/gearbox/encoder effective-radius difference | ros2_control's differential-drive model explicitly provides per-side radius and separation correction multipliers because effective side radii routinely differ from nominal ([diff_drive_controller docs](https://control.ros.org/rolling/doc/ros2_controllers/diff_drive_controller/doc/userdoc.html)) | `[INFERENCE]` Constant percentage ground-speed difference, same per metre in both directions; no encoder-side difference if speed is encoder-closed-loop | `[INFERENCE]` Lifted-pad counting (encoder vs pads) per side; swap motor controllers/cables L↔R and see if the effect follows the motor |

## 3. Track tension

Manufacturer guidance converges on measuring sag, not force:

- Strickland (rubber-track system maker): after driving a minimum distance,
  lift the centre of the belt and measure sag on the top run over the
  longest unsupported section; guideline sag grows with machine weight
  (e.g. ±10 mm class bands), and the belt must be re-checked and corrected
  with the grease tensioner
  ([Strickland manual, §3.3](https://www.stricklandtracks.com/userfiles/images/website_imgs/RTS%20Operations%20Manual-min.pdf)).
  The same manual warns: too loose risks de-tracking, too tight damages
  the system; loss of tension lets the sprocket jump in the belt lugs and
  the belt run off the idler/sprocket (§§3.3, 5).
- Hinowa (tracked undercarriage maker): too loose can derail the track, too
  tight causes component wear and higher fuel consumption; check deflection
  at the point the machine manual specifies, and check idler axial play on
  its tension-adjustment mounting
  ([Hinowa](https://www.hinowa.com/en/latest-news/how-to-properly-inspect-the-undercarriage-of-tracked-machines)).
- Tension is set by moving an idler: Strickland's grease cylinder pushes
  the idler out; SuperDroid's MLT-JR small tracked robot likewise mounts
  "an idler wheel … to a slot in the chassis allowing track tension
  adjustment"
  ([Strickland §3.4](https://www.stricklandtracks.com/userfiles/images/website_imgs/RTS%20Operations%20Manual-min.pdf);
  [SuperDroid MLT-JR wiki](https://www.superdroidrobots.com/wiki-a/index_php/MLT-JR_Support)).

No published sag or tension value for small robots was found in the
manufacturer material consulted: SuperDroid's MLT-JR page describes the
adjustment slot but gives no measurement
([SuperDroid](https://www.superdroidrobots.com/wiki-a/index_php/MLT-JR_Support)),
and no tension specification was found in the Clearpath or Inspectorbots
material searched for this note. `[INFERENCE]` A fixed-centre design with
no tensioner has no adjustment to absorb belt-length tolerance, stretch
and wear, so its operating tension is whatever the as-built centre distance
and belt length produce — and any left/right difference in those tolerances
shows up directly as a tension/sag difference.

## 4. Forward vs reverse asymmetry

In any belt or chain loop one span is the tight (pulling) side and the
other the slack side, and the two spans swap roles when the drive reverses;
drive-handbook practice therefore puts idlers on the slack side and warns
that reversing can move the idler onto the tight side
([SDP/SI handbook](https://sdp-si.com/D820/PDFS/Technical-Section.pdf);
[Gates manual](https://www.gates.com/content/dam/documents-library/operating-manuals/preventive-maintenance-manual-en.pdf)).
Strickland's operating precautions also prescribe driving up gradients
idler first and down gradients sprocket first, but give no reason, so they
are not evidence for the tight/slack effect
([Strickland, Operating Precautions](https://www.stricklandtracks.com/userfiles/images/website_imgs/RTS%20Operations%20Manual-min.pdf)).
`[INFERENCE]` For an end-mounted drive sprocket, whichever loop span feeds
belt into the sprocket is the span under tension in that direction of
travel; the returning span carries the sag. If belt engagement at the
sprocket is marginal (slack belt, worn lugs/teeth), the direction in which
the slack span is the entering span is the direction that can ratchet or
climb, so ground distance lost per encoder count can differ forward vs
reverse on the same side.

## 5. Control and estimation practice

- Treat encoder odometry as a model, not a measurement of ground motion:
  the standard ROS 2 controller integrates the ideal differential-drive
  equations from encoder feedback and exposes separation/radius correction
  multipliers; it has no slip or ICR estimation
  ([diff_drive_controller docs](https://control.ros.org/rolling/doc/ros2_controllers/diff_drive_controller/doc/userdoc.html);
  [ROS 2 wheeled-robot kinematics](https://control.ros.org/rolling/doc/ros2_controllers/doc/mobile_robot_kinematics.html)).
  Its documentation advises tuning odometry covariance to sampled robot
  data rather than trusting nominal values (same source).
- Fuse, don't duplicate: robot_localization's guidance for a planar robot
  is to fuse wheel-odometry *velocities* plus IMU yaw rate/attitude, not
  encoder pose and velocity together, since both come from the same source;
  it also warns against fusing noisy lateral acceleration that the vehicle
  cannot actually use
  ([robot_localization, Configuring Robot Localization](https://raw.githubusercontent.com/cra-ros-pkg/robot_localization/ros2/doc/configuring_robot_localization.rst)).
  Nav2's odometry setup follows the same pattern, configuring
  robot_localization to fuse commands/odometry with inertial sensing
  ([Nav2, Setting Up Odometry](https://docs.nav2.org/rolling/configuration_and_development/first_time_robot_setup_guide/odom/setup_odom/)).
- Close the heading loop on a ground-truth yaw source: yaw-rate feedback
  from a gyro (or lidar odometry) corrects the actual rotation regardless
  of which slip mechanism caused it, whereas encoder-only control cannot
  see slip at all. `[INFERENCE]` based on the slip equations in §1: the
  loop must be able to command unequal track speeds to cancel a non-zero
  $\alpha_r-\alpha_l$.
- Calibrate the effective geometry experimentally: Martinez/Mandow-style
  ICR fitting from externally measured trajectories (laser/lidar
  localisation in Wang et al.'s experiments) replaces nominal separation
  with the effective separation $y_l-y_r$, and can be refitted per surface
  and speed band
  ([Martinez et al. 2005](https://doi.org/10.1177/0278364905058239);
  [Mandow et al. 2007](https://doi.org/10.1109/IROS.2007.4399139);
  [Wang et al. 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4481911/)).
  Nav2 ships the same idea as a stock behaviour tree that drives repeated
  squares for odometry calibration
  ([Nav2 odometry_calibration.xml](https://github.com/ros-navigation/navigation2/blob/main/nav2_bt_navigator/behavior_trees/odometry_calibration.xml)).
- Estimate slip explicitly where it matters: Endo et al.'s empirical
  formula estimates longitudinal slip during rotation from IMU angular
  velocity and encoder rotational velocity, as reviewed by Yamauchi et al.,
  who extend it with lateral-slip models for straight running
  ([Yamauchi et al. 2017](https://link.springer.com/article/10.1186/s40648-017-0095-1)).

## 6. Mapping the measured signature onto the candidates `[INFERENCE]`

Everything in this section is `[INFERENCE]` from the measured behaviour
supplied with the assignment: forward curve ≈ +15…+24 °/m, reverse
≈ +6…+11 °/m in drive tests with encoders reporting almost no turn; one
short reverse run later went essentially straight on gyro and lidar.

- Direction dependence (forward ≈ 2–3× reverse) fits a mechanism that
  swaps with travel direction — the tight/slack-span effect of §4 acting
  on a marginal belt/sprocket engagement on one side — better than a pure
  effective-radius or motor-ratio error, which would cost the same
  ground distance per encoder count in both directions.
- Encoders reporting ≈ no turn while the gyro reports the curve places the
  loss after the encoders. The Beast's encoder counts 13 pulses per motor
  turn and 13 × 42 per output turn of the 1:42 gearbox, so it reads the
  motor shaft ([DCGM-3865 wiki](https://www.waveshare.com/wiki/DCGM-3865-12V-EN-240RPM)),
  so anything from the gearbox onward (gearbox, coupling, sprocket on its
  shaft, belt on the sprocket, belt on the floor) is invisible to the
  encoders, while the board's motor speed control cannot be the cause.
- Load-distribution (centre-of-mass offset) and tread/friction asymmetry
  fit only partially: both predict a persistent per-metre curve in reverse
  too (present in drive tests, weaker/absent in the later short reverse
  runs — but those runs are short and one was confounded by the collision
  monitor slowing mid-run, so they weakly discriminate).
- Floor unevenness fits the run-to-run variability but not a systematic
  forward/reverse difference on the same floor.

Discriminating tests. They split the path into two links: motor to belt,
and belt to floor.

1. Motor to belt, on the floor. Mark one pad per side next to a point
   fixed to the chassis, drive a measured encoder distance forward and
   reverse, and count each mark's travel past that point in whole laps
   plus pads; a few runs give only a few laps, so the leftover pads carry
   the resolution. Both belts have the same pad count, so the two sides
   should agree pad for pad. A side
   that falls behind is losing motion between the motor and its belt:
   gearbox, coupling, sprocket on its shaft, or the belt skipping
   sprocket teeth. Floor slip cannot cause this: the count is relative to
   the chassis, which the belt circulates around whether or not the
   robot moves over the ground. The same count with the robot lifted
   shows only losses that need no load; a clean lifted count does not
   rule out a coupling or sprocket that slips only under torque, so the
   loaded count is the one that decides.
2. Belt to floor. `beast drive-test` does not measure this directly: its
   "slip" figure is the gyro's turn minus the encoders' turn, divided by
   the encoders' own distance (`summarize` in
   `drive_test.py`).
   That is a yaw discrepancy, not a longitudinal slip ratio, and it reads
   no lidar. A slip ratio per Yamauchi et al. needs ground distance from
   an outside reference (lidar odometry or a tape on the floor) compared
   with encoder distance, and it says nothing per side without also using
   the turn.
3. Belt swap. Swapping the belts side for side, then repeating tests 1
   and 2, separates belt-local causes (stretch, lugs, tread) from
   side-local ones (sprocket, rollers, load). How hard the belts are to
   remove on the Beast is not known, so this is last.

## Sources

- Martinez et al. 2005, IJRR: https://doi.org/10.1177/0278364905058239
- Mandow et al. 2007, IROS: https://doi.org/10.1109/IROS.2007.4399139
- Wang et al. 2015, Sensors: https://pmc.ncbi.nlm.nih.gov/articles/PMC4481911/
- Wong & Chiang 2001: https://doi.org/10.1243/0954407011525683
- Wong 2022, Theory of Ground Vehicles ch. 6: https://doi.org/10.1002/9781119719984.ch6
- Yamauchi et al. 2017, ROBOMECH J.: https://link.springer.com/article/10.1186/s40648-017-0095-1
- Strickland Tracks operations manual: https://www.stricklandtracks.com/userfiles/images/website_imgs/RTS%20Operations%20Manual-min.pdf
- Hinowa undercarriage guide: https://www.hinowa.com/en/latest-news/how-to-properly-inspect-the-undercarriage-of-tracked-machines
- SuperDroid MLT-JR wiki: https://www.superdroidrobots.com/wiki-a/index_php/MLT-JR_Support
- Gates preventive maintenance manual: https://www.gates.com/content/dam/documents-library/operating-manuals/preventive-maintenance-manual-en.pdf
- SDP/SI timing-belt handbook: https://sdp-si.com/D820/PDFS/Technical-Section.pdf
- ros2_control diff_drive_controller: https://control.ros.org/rolling/doc/ros2_controllers/diff_drive_controller/doc/userdoc.html
- robot_localization docs: https://raw.githubusercontent.com/cra-ros-pkg/robot_localization/ros2/doc/configuring_robot_localization.rst
- Nav2 odometry setup: https://docs.nav2.org/rolling/configuration_and_development/first_time_robot_setup_guide/odom/setup_odom/
- Nav2 odometry calibration tree: https://github.com/ros-navigation/navigation2/blob/main/nav2_bt_navigator/behavior_trees/odometry_calibration.xml
- Waveshare DCGM-3865 motor wiki: https://www.waveshare.com/wiki/DCGM-3865-12V-EN-240RPM
