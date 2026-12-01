/* hello_dance.c — an example Move skill for Mini Pupper 4.
 *
 * Mini Pupper says hello: a happy face, a look around, a wiggle, a short walk
 * forward and a turn, then it stands still again. About 12 seconds.
 *
 *   mpx move build src/hello_dance.c --validate
 *   mpx move upload build/hello_dance.wasm --ip <robot IP>
 *   mpx move run hello_dance.wasm --ip <robot IP>
 *
 * Every robot function is declared in include/mpx_host.h. Strings are passed
 * as pointers into the skill's memory, so they are cast to int.
 */

#include "mpx_host.h"

/* Print a line to the robot's log (the serial monitor). */
static void say(const char *text)
{
    int n = 0;
    while (text[n]) n++;
    print((int)text, n);
}

/* Run a built-in move by name for some time, then stop it.
 * Names: "advance", "back", "left", "right", "turnL", "turnR", "lookleft",
 * "lookright", "lookup", "lookdown", "wiggle", "buttshrug", "jump" ...
 * (the robot lists them all: GET /v1/robot/moves) */
static void move_for(const char *move, int ms)
{
    robot_gait((int)move);
    robot_delay_ms(ms);
    robot_gait((int)"none");
    robot_delay_ms(300);   /* let it settle before the next move */
}

/* Called once when the skill runs. */
void on_start(void)
{
    say("hello_dance: start\n");

    /* 1. A happy face and a greeting on the screen */
    display_show_emotion((int)"happy");
    robot_delay_ms(1000);
    display_show_text((int)"Hello!");

    /* 2. Look left, then right */
    move_for("lookleft", 1000);
    move_for("lookright", 1000);

    /* 3. A little wiggle */
    move_for("wiggle", 2000);

    /* 4. Walk forward for 2 s, then turn left for 2 s */
    move_for("advance", 2000);
    move_for("turnL", 2000);

    /* 5. Back to the normal face, standing still */
    display_face();
    say("hello_dance: done\n");
}
