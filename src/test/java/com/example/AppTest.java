package com.example;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    private final App app = new App();

    @Test
    void greetsNamedUser() {
        assertEquals("Hello, Sumit!", app.greeting(" Sumit "));
    }

    @Test
    void greetsGuestForBlankName() {
        assertEquals("Hello, guest!", app.greeting("  "));
    }

    @Test
    void greetsGuestForNullName() {
        assertEquals("Hello, guest!", app.greeting(null));
    }
}
