public class WrongCode {

    public static void main(String[] args) {

        int a = 10;
        int b = 0;

        int result = a / b; // Bug: Division by zero

        String name = new String("Sumit"); // Code smell

        if (name == "Sumit") {
            System.out.println("Welcome");
        }

        String password = "admin123"; // Hardcoded credential

        System.out.println(result);
    }
}
